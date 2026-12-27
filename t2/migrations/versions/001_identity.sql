create role trust_migration;
create role trust_entry;
create role trust_api;
create role trust_dispatch;
create role trust_worker_backend;
create role trust_lifecycle;
create schema trust authorization trust_migration;
set local role trust_migration;
set local search_path = trust, pg_catalog;
alter default privileges revoke execute on functions from public;
grant usage on schema trust to trust_entry, trust_api;
create type member_role as enum ('owner','security_admin','reviewer','contributor','viewer');
create type member_state as enum ('active','suspended','removed');

create table users (
 id uuid primary key default gen_random_uuid(),
 issuer text not null check (issuer <> ''), subject text not null check (subject <> ''),
 email text not null check (email = lower(trim(email)) and email <> ''),
 display_name text not null, active boolean not null default true,
 created_at timestamptz not null default now(), unique(issuer,subject)
);
create table organizations (
 id uuid primary key default gen_random_uuid(), name text not null check(trim(name)<>''),
 slug text not null unique check(slug ~ '^[a-z0-9-]{1,64}$'),
 timezone text not null, active boolean not null default true,
 created_at timestamptz not null default now()
);
create table memberships (
 id uuid primary key default gen_random_uuid(),
 org uuid not null references organizations, user_id uuid not null references users,
 role member_role not null, state member_state not null default 'active',
 revision bigint not null default 1 check(revision>0),
 created_at timestamptz not null default now(), unique(org,id), unique(org,user_id)
);
create index active_users on memberships(user_id,org) where state='active';
create table invitations (
 id uuid primary key default gen_random_uuid(), org uuid not null references organizations,
 invited_by uuid not null, email text not null check(email=lower(trim(email)) and email<>''),
 role member_role not null, token_hash bytea unique not null check(octet_length(token_hash)=32),
 created_at timestamptz not null default now(), expires_at timestamptz not null,
 state text not null default 'pending' check(state in ('pending','accepted','revoked','expired')),
 revision bigint not null default 1 check(revision>0),
 accepted_by uuid, unique(org,id), check((state='accepted')=(accepted_by is not null)),
 check(expires_at=created_at+interval '24 hours'),
 foreign key(org,invited_by) references memberships(org,id),
 foreign key(org,accepted_by) references memberships(org,id)
);
create unique index pending_invites on invitations(org,email) where state='pending';
create table audit (
 id uuid primary key default gen_random_uuid(), org uuid not null references organizations,
 actor uuid not null, action text not null check(action in ('create','invite','accept','change','revoke')),
 target_type text not null check(target_type in ('organization','membership','invitation')),
 target uuid not null, result text not null check(result in ('ok','denied')),
 correlation uuid not null, occurred_at timestamptz not null default clock_timestamp(),
 unique(org,id), foreign key(org,actor) references memberships(org,id)
);
create index audit_time on audit(org,occurred_at,id);
create table platform_events (
 id uuid primary key default gen_random_uuid(), principal uuid references users,
 event text not null check(event in ('denied','disabled','login','reset')),
 correlation uuid not null, occurred_at timestamptz not null default clock_timestamp()
);
-- Bootstrap requests have no tenant until the transaction succeeds.
create table bootstrap_keys (
 id uuid primary key default gen_random_uuid(), principal uuid not null references users,
 operation text not null check(operation in ('create','accept')),
 target uuid not null default '00000000-0000-0000-0000-000000000000',
 request_key uuid not null, digest bytea not null check(octet_length(digest)=32),
 org uuid not null, member uuid not null, created_at timestamptz not null default now(),
 unique(principal,operation,target,request_key), unique(org,id),
 foreign key(org,member) references memberships(org,id)
);
create table request_keys (
 id uuid primary key default gen_random_uuid(), org uuid not null references organizations,
 principal uuid not null references users, operation text not null check(operation in ('invite','change')),
 target uuid not null, request_key uuid not null, digest bytea not null check(octet_length(digest)=32),
 result_id uuid not null, revision bigint not null check(revision>0),
 created_at timestamptz not null default now(), unique(org,id),
 unique(principal,org,operation,target,request_key),
 foreign key(org,principal) references memberships(org,user_id)
);
grant select,insert on users,organizations,memberships,invitations,bootstrap_keys,request_keys to trust_entry;
grant insert on audit to trust_entry;
grant update(email,display_name) on users to trust_entry;
grant update(name) on organizations to trust_entry;
grant update(role,state,revision) on memberships to trust_entry;
grant update(state,revision,accepted_by) on invitations to trust_entry;
grant create on schema trust to trust_entry;
reset role;
set local role trust_entry;
alter default privileges revoke execute on functions from public;

-- Only the authenticated backend sets these transaction-local claims.
create function trust.actor() returns uuid language sql stable security definer
set search_path=pg_catalog,pg_temp as $$
 select id from trust.users where active and issuer=current_setting('trust.issuer',true)
 and subject=current_setting('trust.subject',true)
$$;
create function trust.identify() returns uuid language plpgsql security definer
set search_path=pg_catalog,pg_temp as $$
declare uid uuid;
begin
 insert into trust.users(issuer,subject,email,display_name)
 values(current_setting('trust.issuer'),current_setting('trust.subject'),
 lower(trim(current_setting('trust.verified_email'))),current_setting('trust.display_name'))
 on conflict(issuer,subject) do update set email=excluded.email,display_name=excluded.display_name
 where users.active returning id into uid;
 if uid is null then raise insufficient_privilege; end if;
 return uid;
end $$;
create function trust.discover() returns table(org uuid,member uuid,role trust.member_role)
language sql stable security definer set search_path=pg_catalog,pg_temp as $$
 select m.org,m.id,m.role from trust.memberships m join trust.organizations o on o.id=m.org
 where m.user_id=trust.actor() and o.active and m.state='active'
$$;
create function trust.access(t uuid) returns trust.member_role language sql stable security definer
set search_path=pg_catalog,pg_temp as $$
 select role from trust.discover() where org=t and t::text=current_setting('trust.org',true)
$$;
grant execute on function trust.identify(),trust.discover(),trust.access(uuid) to trust_api;

-- One transaction per request. Hash typed inputs here so callers cannot
-- accidentally reuse a digest across different operations.
create function trust.mutate(
 op text, k uuid, correlation_id uuid, tenant uuid default null,
 target_id uuid default '00000000-0000-0000-0000-000000000000',
 expected bigint default null, new_role trust.member_role default null,
 new_state trust.member_state default null, address text default null,
 token_digest bytea default null, org_name text default null,
 org_slug text default null, zone text default null
) returns table(organization_id uuid,result_id uuid,revision bigint)
language plpgsql security definer set search_path=pg_catalog,pg_temp as $$
declare
 uid uuid := trust.actor();
 me trust.memberships;
 old_member trust.memberships;
 inv trust.invitations;
 prior trust.request_keys;
 boot trust.bootstrap_keys;
 zero constant uuid := '00000000-0000-0000-0000-000000000000';
 h bytea;
 t uuid := tenant;
 rid uuid;
 rev bigint := 1;
 stamp timestamptz;
begin
 -- A waiter must take a fresh snapshot after the organization lock.
 if current_setting('transaction_isolation') <> 'read committed' then
   raise exception 'requires read committed' using errcode='25000';
 end if;
 if uid is null or k is null or correlation_id is null or target_id is null or
    op is null or op not in ('create','invite','accept','change') or
    (op in ('create','accept')) <> (tenant is null) or
    (op='change') <> (target_id<>zero) then raise insufficient_privilege; end if;
 address := lower(trim(address));
 h := sha256(convert_to(jsonb_build_array(expected,new_role,new_state,address,
    case when op='accept' then encode(token_digest,'hex') end,org_name,org_slug,zone)::text,'UTF8'));
 -- Serialize equal keys before allocating a tenant or looking up an invitation.
 perform pg_advisory_xact_lock(hashtextextended(uid::text||k::text,0));
 if tenant is null then
   select * into boot from trust.bootstrap_keys b where b.principal=uid and b.operation=op
    and b.request_key=k and b.target=target_id;
   if found then
     if boot.digest<>h then raise exception 'key conflict' using errcode='22023'; end if;
     t:=boot.org;
   elsif op='create' then
     if not exists(select from pg_catalog.pg_timezone_names where name=zone) then
       raise invalid_parameter_value;
     end if;
     insert into trust.organizations(name,slug,timezone) values(org_name,org_slug,zone) returning id into t;
   else
     select i.org into t from trust.invitations i where i.token_hash=token_digest;
   end if;
 end if;
 perform 1 from trust.organizations where id=t and active for update;
 if not found then raise insufficient_privilege; end if;
 perform 1 from trust.users where id=uid and active for share;
 if not found then raise insufficient_privilege; end if;
 select * into me from trust.memberships m where m.org=t and m.user_id=uid;
 if boot.id is not null then
   if me.id is distinct from boot.member or me.state<>'active' or
      (op='create' and me.role<>'owner') then raise insufficient_privilege; end if;
   return query select t,me.id,1::bigint;
   return;
 end if;
 if tenant is not null then
   if trust.access(t) is null or me.role not in ('owner','security_admin') then
     raise insufficient_privilege;
   end if;
   select * into prior from trust.request_keys r where r.org=t and r.principal=uid and
     r.operation=op and r.target=target_id and r.request_key=k;
   if op='change' then
     select * into old_member from trust.memberships m where m.org=t and m.id=target_id;
     if not found or (new_role is null)=(new_state is null) then raise insufficient_privilege; end if;
   end if;
   if me.role='security_admin' and (old_member.role in ('owner','security_admin')
      or new_role in ('owner','security_admin')) then raise insufficient_privilege; end if;
   if prior.id is not null then
     if prior.digest<>h then raise exception 'key conflict' using errcode='22023'; end if;
     return query select t,prior.result_id,prior.revision;
     return;
   end if;
 end if;

 case op
 when 'create' then
   insert into trust.memberships(org,user_id,role) values(t,uid,'owner') returning id into rid;
 when 'invite' then
   if exists(select from trust.invitations i where i.org=t and i.email=address and i.state='pending'
       and me.role='security_admin' and i.role in ('owner','security_admin')) then raise insufficient_privilege; end if;
   with cancelled as (
     update trust.invitations i set state='revoked',revision=i.revision+1
     where i.org=t and i.email=address and i.state='pending' returning id
   ) insert into trust.audit(org,actor,action,target_type,target,result,correlation)
     select t,me.id,'revoke','invitation',id,'ok',correlation_id from cancelled;
   stamp:=clock_timestamp();
   insert into trust.invitations(org,invited_by,email,role,token_hash,created_at,expires_at)
   values(t,me.id,address,new_role,token_digest,stamp,stamp+interval '24 hours') returning id into rid;
 when 'accept' then
   select i.* into inv from trust.invitations i
   join trust.memberships m on m.org=i.org and m.id=i.invited_by
   join trust.users u on u.id=m.user_id
   where i.org=t and i.token_hash=token_digest and i.state='pending'
     and i.email=lower(trim(current_setting('trust.verified_email',true)))
     and i.email=(select email from trust.users where id=uid)
     and m.state='active' and u.active and (m.role='owner' or
       (m.role='security_admin' and i.role not in ('owner','security_admin'))) for share of u;
   if not found or inv.expires_at<=clock_timestamp() or me.id is not null then raise insufficient_privilege; end if;
   insert into trust.memberships(org,user_id,role) values(t,uid,inv.role) returning id into rid;
   update trust.invitations i set state='accepted',accepted_by=rid,revision=i.revision+1 where id=inv.id;
 when 'change' then
   if old_member.revision is distinct from expected then raise exception 'revision conflict' using errcode='22023'; end if;
   update trust.memberships m set role=coalesce(new_role,m.role),state=coalesce(new_state,m.state),
     revision=m.revision+1 where m.org=t and m.id=target_id returning m.id,m.revision into rid,rev;
   if not exists(select from trust.memberships m join trust.users u on m.user_id=u.id
      where m.org=t and m.role='owner' and m.state='active' and u.active) then raise insufficient_privilege; end if;
 end case;
 if tenant is null then
   insert into trust.bootstrap_keys(principal,operation,request_key,digest,org,member) values(uid,op,k,h,t,rid);
 else
   insert into trust.request_keys(org,principal,operation,target,request_key,digest,result_id,revision)
   values(t,uid,op,target_id,k,h,rid,rev);
 end if;
 insert into trust.audit(org,actor,action,target_type,target,result,correlation)
 values(t,coalesce(me.id,rid),op,case op when 'create' then 'organization' when 'invite' then 'invitation'
 else 'membership' end,case when op='create' then t else rid end,'ok',correlation_id);
 return query select t,rid,rev;
end $$;
grant execute on function trust.mutate to trust_api;
reset role;
set local role trust_migration;
revoke create on schema trust from trust_entry;
do $$
declare tab text;
begin
 foreach tab in array array['organizations','memberships','invitations','request_keys','bootstrap_keys','audit'] loop
   execute format('alter table trust.%I enable row level security',tab);
   execute format('alter table trust.%I force row level security',tab);
   execute format('create policy internal on trust.%I to trust_entry using(true) with check(true)',tab);
 end loop;
end $$;
create policy profile on organizations for select to trust_api using(trust.access(id) is not null);
create policy roster on memberships for select to trust_api using(trust.access(org) in ('owner','security_admin'));
create policy history on audit for select to trust_api using(trust.access(org) in ('owner','security_admin'));
grant select on organizations,audit to trust_api;
grant select(org,id,role,state,revision) on memberships to trust_api;
reset role;
reset search_path;
