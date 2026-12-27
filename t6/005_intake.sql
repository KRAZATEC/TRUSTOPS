-- T6. Only the intake backend may translate a storage measurement into a version.
create role trust_intake nologin;
create schema intake authorization trust_migration;
grant usage on schema intake to trust_intake,trust_evidence;
grant create on schema intake to trust_evidence;
grant usage on schema delivery to trust_evidence;
grant select(org,id,version_id) on delivery.outbox to trust_evidence;
create policy intake_receipts on delivery.outbox for select to trust_evidence
 using(org::text=current_setting('trust.org',true));

set local role trust_migration;
create table intake.confirmations (
 id uuid primary key default gen_random_uuid(), org uuid not null references trust.organizations,
 uploader uuid not null, document_id uuid not null, request_key uuid not null,
 session_id uuid not null, request_digest bytea not null check(octet_length(request_digest)=32),
 created_at timestamptz not null default clock_timestamp(),
 unique(org,id),unique(org,uploader,document_id,request_key),
 foreign key(org,uploader) references trust.memberships(org,id),
 foreign key(org,document_id) references evidence.documents(org,id),
 foreign key(org,session_id) references evidence.upload_sessions(org,id)
);
alter table intake.confirmations enable row level security;
alter table intake.confirmations force row level security;
create policy local_scope on intake.confirmations to trust_evidence
 using(org::text=current_setting('trust.org',true)) with check(org::text=current_setting('trust.org',true));
grant select,insert on intake.confirmations to trust_evidence;
reset role;
set local role trust_evidence;

create function intake.binding(t uuid,doc uuid,sid uuid,v uuid,prior uuid,ack boolean)
returns jsonb language plpgsql security definer set search_path=pg_catalog,pg_temp as $$
declare actor uuid:=trust.evidence_actor(t);
 s evidence.upload_sessions;
 r trust.member_role:=trust.access(t);
 e uuid;
begin
 select u.* into s from evidence.upload_sessions u join evidence.documents d on d.org=u.org and d.id=u.document_id
  where u.org=t and u.id=sid and u.candidate=v and u.document_id=doc and u.uploader=actor
    and (d.sensitivity='confidential' or r in ('owner','security_admin','reviewer'));
 if not found or r='viewer' or (s.predecessor is not null and r not in ('owner','security_admin'))
 then raise insufficient_privilege; end if;
 if prior is distinct from s.predecessor or ack is distinct from (prior is not null) then
    raise invalid_parameter_value;
 end if;
 if s.state='confirmed' then
   select id into strict e from delivery.outbox where org=t and version_id=v;
   return jsonb_build_object('status','confirmed','event_id',e,'version_id',v,'evidence_id',v);
 end if;
 if s.state<>'reserved' then return jsonb_build_object('status',s.state); end if;
 return jsonb_build_object('status','reserved','bucket',s.bucket,'key',s.object_key,'size_bytes',s.size_bytes,
   'sha256',encode(s.digest,'hex'),'expires_at',s.deadline,'expired',s.deadline<=clock_timestamp());
end $$;

create function intake.reserve(t uuid,sid uuid,corr uuid,doc uuid,prior uuid,owner_id uuid,
 title text,category text,sensitivity text,bucket text,filename text,bytes bigint,digest bytea,
 effective date,due date,expiry date)
returns jsonb language plpgsql security definer set search_path=pg_catalog,pg_temp as $$
declare row_data record; binding jsonb;
begin
 select * into strict row_data from evidence.reserve(t,sid,corr,doc,prior,owner_id,title,category,
    sensitivity,bucket,filename,'application/pdf',bytes,digest,effective,due,expiry);
 binding:=intake.binding(t,row_data.document_id,sid,row_data.candidate,prior,prior is not null);
 if binding->>'status'<>'reserved' then raise invalid_parameter_value; end if;
 if prior is not null and not exists(select from evidence.documents d
     where d.org=t and d.id=doc and d.current_version=prior)
 then raise invalid_parameter_value; end if;
 return binding||jsonb_build_object('document_id',row_data.document_id,'session_id',sid,'version_id',row_data.candidate);
end $$;

create function intake.confirm(t uuid,doc uuid,sid uuid,v uuid,prior uuid,ack boolean,
 k uuid,corr uuid,generation text,bytes bigint,digest bytea)
returns jsonb language plpgsql security definer set search_path=pg_catalog,pg_temp as $$
declare actor uuid:=trust.evidence_actor(t);
 h bytea:=sha256(convert_to(jsonb_build_array(sid,v,prior,ack)::text,'UTF8'));
 result text;
begin
 insert into intake.confirmations(org,uploader,document_id,request_key,session_id,request_digest)
 values(t,actor,doc,k,sid,h) on conflict do nothing;
 if not exists(select from intake.confirmations c where c.org=t and c.uploader=actor and c.document_id=doc
    and c.request_key=k and c.request_digest=h) then raise invalid_parameter_value; end if;
 result:=evidence.confirm(t,doc,sid,v,prior,ack,generation,bytes,digest,corr);
 if result='confirmed' then return intake.binding(t,doc,sid,v,prior,ack); end if;
 return jsonb_build_object('status',result);
end $$;
revoke execute on all functions in schema intake from public;
grant execute on all functions in schema intake to trust_intake;
reset role;
revoke create on schema intake from trust_evidence;
