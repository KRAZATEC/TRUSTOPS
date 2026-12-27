-- Trusted functions operate inside the authenticated tenant. No application
-- login owns tables or receives raw queue access.
create role trust_delivery nologin;
create role trust_ops nologin;
create role trust_reaper nologin;
create schema delivery authorization trust_migration;
grant usage on schema trust,evidence to trust_delivery;
grant select(id,active),update(name) on trust.organizations to trust_delivery;
create policy delivery_scope on trust.organizations for select to trust_delivery
 using(id::text=current_setting('trust.org',true));
create policy delivery_lock on trust.organizations for update to trust_delivery
 using(id::text=current_setting('trust.org',true)) with check(false);
grant select on evidence.documents,evidence.versions,evidence.version_state to trust_delivery;
grant update(current_version) on evidence.documents to trust_delivery;
grant update(processing,revision,code,changed_at,scan,extraction) on evidence.version_state to trust_delivery;
grant execute on function evidence.start_processing,evidence.fail,evidence.publish to trust_delivery;
create policy delivery_scope on evidence.documents to trust_delivery using(org::text=current_setting('trust.org',true));
create policy delivery_scope on evidence.versions for select to trust_delivery using(org::text=current_setting('trust.org',true));
create policy delivery_scope on evidence.version_state to trust_delivery using(org::text=current_setting('trust.org',true));

set local role trust_migration;
set local search_path=delivery,pg_catalog;
grant usage on schema delivery to trust_delivery,trust_dispatch,trust_worker_backend,trust_ops,trust_reaper;
grant create on schema delivery to trust_delivery;

create type dispatch_state as enum ('pending','dispatching','accepted','retry_wait','cancelled','dead_letter');
create type job_state as enum ('queued','running','succeeded','retry_wait','cancelled','quarantined','failed');
create type fault as enum ('NETWORK','RATE_LIMIT','UPSTREAM_5XX','DISPATCH_EXPIRED','PERMISSION','BAD_ENVELOPE',
 'INVALID_RESOURCE','LEASE_EXPIRED','STORAGE_UNAVAILABLE','SCANNER_UNAVAILABLE','PARSER_TIMEOUT','MALWARE',
 'ACTIVE_CONTENT','DIGEST_MISMATCH','INVALID_PDF','ENCRYPTED','RESOURCE_LIMIT','RESULT_LIMIT','INVALID_RESULT','SUPERSEDED');

create table outbox (
 id uuid primary key default gen_random_uuid(), org uuid not null references trust.organizations,
 event_type text not null default 'document.uploaded.v1' check(event_type='document.uploaded.v1'),
 document_id uuid not null, version_id uuid not null, correlation_id uuid not null,
 occurred_at timestamptz not null default clock_timestamp(),
 state dispatch_state not null default 'pending', available_at timestamptz not null default clock_timestamp(),
 revision bigint not null default 1 check(revision>0), attempts integer not null default 0 check(attempts>=0),
 used integer not null default 0 check(used between 0 and 4 and used<=attempts),
 claim uuid unique, assignee uuid, deadline timestamptz, job_id uuid,
 code fault, replayable boolean not null default false, paused boolean not null default false,
 unique(org,id), unique(org,event_type,version_id), unique(org,id,version_id),
 foreign key(org,document_id,version_id) references evidence.versions(org,document_id,id),
 check(num_nonnulls(claim,assignee,deadline)=case when state='dispatching' then 3 else 0 end),
 check((job_id is not null)=(state='accepted')),
 check(not replayable or state='dead_letter'),
 check(not paused or (state='dead_letter' and not replayable and used<4))
);
create index outbox_due on outbox(org,available_at,id) where state in ('pending','retry_wait');
create index dispatch_expiry on outbox(org,deadline) where state='dispatching';

create table jobs (
 id uuid primary key default gen_random_uuid(), org uuid not null references trust.organizations,
 event_id uuid not null, version_id uuid not null, correlation_id uuid not null,
 job_type text not null default 'document-processing' check(job_type='document-processing'),
 request_key uuid not null, state job_state not null default 'queued',
 available_at timestamptz not null default clock_timestamp(), revision bigint not null default 1 check(revision>0),
 attempts integer not null default 0 check(attempts>=0), used integer not null default 0 check(used between 0 and 4 and used<=attempts),
 fence bigint not null default 0 check(fence>=attempts),
 lease uuid unique, worker uuid, deadline timestamptz, code fault, replayable boolean not null default false,
 created_at timestamptz not null default clock_timestamp(),
 unique(org,id), unique(org,id,version_id), unique(org,id,event_id), unique(org,job_type,version_id),
 unique(org,job_type,request_key), unique(org,event_id),
 foreign key(org,version_id) references evidence.versions(org,id),
 foreign key(org,event_id,version_id) references outbox(org,id,version_id),
 check(num_nonnulls(lease,worker,deadline)=case when state='running' then 3 else 0 end),
 check(not replayable or state='failed')
);
alter table outbox add foreign key(org,job_id,id) references jobs(org,id,event_id);
create index job_due on jobs(org,available_at,id) where state in ('queued','retry_wait');
create index lease_expiry on jobs(org,deadline) where state='running';

create table workflow_runs (
 id uuid primary key default gen_random_uuid(), org uuid not null references trust.organizations,
 event_id uuid not null, job_id uuid not null, workflow text not null check(workflow='WF-01'),
 workflow_version text not null check(workflow_version='1'), execution_id uuid not null,
 service_id uuid not null, claim uuid not null, accepted_at timestamptz not null default clock_timestamp(),
 unique(org,id), unique(org,event_id,workflow,execution_id), unique(org,event_id),
 foreign key(org,event_id) references outbox(org,id),
 foreign key(org,job_id,event_id) references jobs(org,id,event_id)
);

create table attempts (
 id uuid primary key default gen_random_uuid(), org uuid not null references trust.organizations,
 job_id uuid not null, version_id uuid not null, attempt integer not null check(attempt>0),
 fence bigint not null check(fence>0), worker uuid not null, lease uuid unique not null,
 claim_key uuid not null, state_revision bigint not null check(state_revision>0),
 started_at timestamptz not null, deadline timestamptz not null,
 ended_at timestamptz, outcome job_state, code fault, stage text check(stage in ('read','scan','parse','publish')),
 result_key uuid, result_hash bytea check(octet_length(result_hash)=32),
 unique(org,id), unique(org,job_id,attempt), unique(org,version_id,attempt),
 unique(org,worker,claim_key), unique(org,worker,result_key),
 foreign key(org,job_id,version_id) references jobs(org,id,version_id),
 check(deadline=started_at+interval '120 seconds'),
 check((outcome is null)=(ended_at is null)), check(outcome not in ('queued','running')),
 check((result_key is null)=(result_hash is null))
);
create table journal (
 id uuid primary key default gen_random_uuid(), org uuid not null references trust.organizations,
 event_id uuid not null, job_id uuid, correlation_id uuid not null,
 actor uuid, action text not null check(action in ('enqueued','dispatching','accepted','retry_wait','dead_letter',
   'running','succeeded','cancelled','quarantined','failed','replayed')),
 code fault, attempt integer not null check(attempt>=0),
 reason text check(reason in ('dependency_restored','capacity_restored','timeout_resolved')),
 request_key uuid, expected_revision bigint, occurred_at timestamptz not null default clock_timestamp(),
 unique(org,id), unique(org,actor,request_key),
 foreign key(org,event_id) references outbox(org,id),
 foreign key(org,job_id,event_id) references jobs(org,id,event_id)
);
create index delivery_history on journal(org,occurred_at,id);
do $$
declare rel text;
begin
 foreach rel in array array['outbox','jobs','workflow_runs','attempts','journal'] loop
   execute format('alter table delivery.%I enable row level security',rel);
   execute format('alter table delivery.%I force row level security',rel);
   execute format('create policy tenant on delivery.%I to trust_delivery
       using (org::text=current_setting(''trust.org'',true))
       with check (org::text=current_setting(''trust.org'',true))',rel);
 end loop;
end $$;
grant select,insert on all tables in schema delivery to trust_delivery;
grant update(state,available_at,revision,attempts,used,claim,assignee,deadline,job_id,code,replayable,paused)
 on outbox to trust_delivery;
grant update(state,available_at,revision,attempts,used,fence,lease,worker,deadline,code,replayable)
 on jobs to trust_delivery;
grant update(ended_at,outcome,code,stage,result_key,result_hash) on attempts to trust_delivery;
reset role;
reset search_path;
set local role trust_delivery;
alter default privileges revoke execute on functions from public;

create function delivery.record(t uuid,e uuid,j uuid,who uuid,what text,n integer,
 problem delivery.fault default null,why text default null,k uuid default null,expected bigint default null)
returns void language sql set search_path=pg_catalog,pg_temp as $$
 insert into delivery.journal(org,event_id,job_id,correlation_id,actor,action,attempt,code,reason,request_key,expected_revision)
 select t,e,j,correlation_id,who,what,n,problem,why,k,expected from delivery.outbox where org=t and id=e
$$;

-- Invoked synchronously on the T4 confirmation/supersession audit writes.
create function delivery.on_history() returns trigger language plpgsql security definer
set search_path=pg_catalog,pg_temp as $$
declare e delivery.outbox; j delivery.jobs;
begin
 if new.action='confirmed' then
   insert into delivery.outbox(org,version_id,document_id,correlation_id)
     select new.org,new.version_id,v.document_id,new.correlation from evidence.versions v
     where v.org=new.org and v.id=new.version_id returning * into strict e;
   perform delivery.record(e.org,e.id,null,new.actor,'enqueued',0);
 elsif new.action='superseded' then
   select * into e from delivery.outbox where org=new.org and version_id=new.version_id for update;
   if not found then return new; end if;
   if e.state='accepted' then
     update delivery.jobs set state='cancelled',lease=null,worker=null,deadline=null,
        revision=revision+1,fence=fence+1,code='SUPERSEDED',replayable=false
      where org=e.org and id=e.job_id and (state in ('queued','running','retry_wait') or replayable)
      returning * into j;
     if found then
       update delivery.attempts set outcome='cancelled',ended_at=clock_timestamp(),code='SUPERSEDED'
          where org=e.org and job_id=j.id and outcome is null;
       perform delivery.record(e.org,e.id,j.id,new.actor,'cancelled',j.attempts,'SUPERSEDED');
     end if;
   elsif e.state<>'cancelled' then
     update delivery.outbox set state='cancelled',revision=revision+1,claim=null,assignee=null,
       deadline=null,code='SUPERSEDED',replayable=false,paused=false where org=e.org and id=e.id;
     perform delivery.record(e.org,e.id,null,new.actor,'cancelled',e.attempts,'SUPERSEDED');
   end if;
 end if;
 return new;
end $$;
reset role;
create trigger t5_outbox after insert on evidence.history for each row
 when (new.action in ('confirmed','superseded')) execute function delivery.on_history();
set local role trust_delivery;

create function delivery.active(t uuid) returns boolean language sql
 set search_path=pg_catalog,pg_temp as $$
 select exists(select from trust.organizations where id=t and active for share)
$$;

create function delivery.current_doc(t uuid,v uuid) returns boolean language sql
 set search_path=pg_catalog,pg_temp as $$
 select exists(select from evidence.documents d join evidence.version_state s on s.org=d.org and s.id=d.current_version
   where d.org=t and d.current_version=v and s.retention='retained' and s.superseded_by is null for update of d)
$$;

-- WF-16 uses independent counters for dispatch and execution. NULL means stop.
create function delivery.backoff(n integer, retry_after integer) returns interval
 language sql volatile set search_path=pg_catalog,pg_temp as $$
 select case when n between 1 and 3 and coalesce(retry_after,0) between 0 and 120
 then make_interval(secs=>greatest((array[5,15,45])[n]+floor(random()*4)::int,coalesce(retry_after,0))) end
$$;

create function delivery.dispatch(t uuid,who uuid,receiver uuid)
returns jsonb language plpgsql security definer set search_path=pg_catalog,pg_temp as $$
declare e delivery.outbox; target uuid;
begin
 if not delivery.active(t) or who is null or receiver is null then raise insufficient_privilege; end if;
 select o.id into target from delivery.outbox o
 join evidence.documents d on d.org=o.org and d.current_version=o.version_id
 join evidence.version_state s on s.org=o.org and s.id=o.version_id
 where o.org=t and o.state in ('pending','retry_wait') and o.available_at<=clock_timestamp()
   and s.retention='retained' and s.superseded_by is null and s.processing='pending'
 order by o.available_at,o.id limit 1 for update of d,o skip locked;
 if not found then return null; end if;
 update delivery.outbox set state='dispatching',revision=revision+1,attempts=attempts+1,used=used+1,
    claim=gen_random_uuid(),assignee=receiver,deadline=clock_timestamp()+interval '30 seconds',code=null
 where org=t and id=target returning * into e;
 perform delivery.record(t,e.id,null,who,'dispatching',e.attempts);
 return jsonb_build_object('claim',e.claim,'deadline',e.deadline,'envelope',jsonb_build_object(
    'event_id',e.id,'event_type',e.event_type,'occurred_at',e.occurred_at,'organization_id',t,
    'resource_type','document_version','resource_id',e.version_id,'document_id',e.document_id,
    'correlation_id',e.correlation_id,'workflow','WF-01','workflow_version','1'));
end $$;

create function delivery.dispatch_error(t uuid,eid uuid,token uuid,who uuid,
 problem delivery.fault,retry_after integer default null)
returns text language plpgsql security definer set search_path=pg_catalog,pg_temp as $$
declare e delivery.outbox; pause interval; transient boolean;
begin
 select * into e from delivery.outbox where org=t and id=eid for update;
 if not found then raise insufficient_privilege; end if;
 if e.state='accepted' then return 'accepted'; end if;
 if e.state<>'dispatching' or e.claim is distinct from token then raise invalid_parameter_value; end if;
 if e.deadline<=clock_timestamp() then problem:='DISPATCH_EXPIRED'; retry_after:=null;
 elsif problem is null or problem not in ('NETWORK','RATE_LIMIT','UPSTREAM_5XX','PERMISSION','BAD_ENVELOPE','INVALID_RESOURCE')
       or retry_after<0 then raise invalid_parameter_value; end if;
 transient:=problem in ('NETWORK','RATE_LIMIT','UPSTREAM_5XX','DISPATCH_EXPIRED');
 if transient then pause:=delivery.backoff(e.used,retry_after); end if;
 update delivery.outbox set state=case when pause is null then 'dead_letter' else 'retry_wait' end::delivery.dispatch_state,
   code=problem,replayable=transient and pause is null and e.used=4,
   paused=transient and pause is null and e.used<4,
   available_at=clock_timestamp()+coalesce(pause,interval '0'),
   revision=revision+1,claim=null,assignee=null,deadline=null
   where org=t and id=eid returning * into e;
 perform delivery.record(t,eid,null,who,e.state::text,e.attempts,problem);
 return e.state::text;
end $$;

create function delivery.accept(t uuid,who uuid,eid uuid,token uuid,v uuid,doc uuid,execution uuid,k uuid)
returns jsonb language plpgsql security definer set search_path=pg_catalog,pg_temp as $$
declare e delivery.outbox; j delivery.jobs; duplicate boolean;
begin
 if not delivery.active(t) or not delivery.current_doc(t,v) then raise insufficient_privilege; end if;
 select * into e from delivery.outbox where org=t and id=eid and version_id=v and document_id=doc for update;
 if not found then raise insufficient_privilege; end if;
 duplicate:=e.state='accepted';
 if duplicate then
   select x.* into j from delivery.jobs x join delivery.workflow_runs r on r.org=x.org and r.job_id=x.id
    where x.org=t and x.id=e.job_id and r.service_id=who and r.claim=token and x.request_key=k;
   if not found then raise insufficient_privilege; end if;
 else
   if e.state<>'dispatching' or e.assignee is distinct from who or e.claim is distinct from token
      or e.deadline<=clock_timestamp() then raise insufficient_privilege; end if;
   insert into delivery.jobs(org,event_id,version_id,correlation_id,request_key)
    values(t,eid,v,e.correlation_id,k) returning * into j;
   insert into delivery.workflow_runs(org,event_id,job_id,workflow,workflow_version,execution_id,service_id,claim)
    values(t,eid,j.id,'WF-01','1',execution,who,token);
   update delivery.outbox set state='accepted',job_id=j.id,revision=revision+1,
     assignee=null,claim=null,deadline=null where org=t and id=eid;
   perform delivery.record(t,eid,j.id,who,'accepted',e.attempts);
 end if;
 return jsonb_build_object('job_id',j.id,'status',j.state,'replay',duplicate);
end $$;

create function delivery.status(t uuid,who uuid,eid uuid,jid uuid) returns jsonb
 language sql stable security definer set search_path=pg_catalog,pg_temp as $$
 select jsonb_build_object('job_id',j.id,'status',j.state,'attempt',j.attempts,'code',j.code,'correlation_id',j.correlation_id)
 from delivery.jobs j join delivery.workflow_runs r on j.org=r.org and j.id=r.job_id
 where j.org=t and j.id=jid and r.service_id=who and r.event_id=eid
   and exists(select from trust.organizations where id=t and active)
$$;

create function delivery.claim(t uuid,who uuid,k uuid)
returns jsonb language plpgsql security definer set search_path=pg_catalog,pg_temp as $$
declare j delivery.jobs; a delivery.attempts; x evidence.versions; target uuid;
 stamp timestamptz; rev bigint;
begin
 if not delivery.active(t) or who is null or k is null or current_setting('transaction_isolation')<>'read committed'
 then raise insufficient_privilege; end if;
 -- Serialize the two-slot check and claim-key lookup within a tenant.
 perform pg_advisory_xact_lock(hashtextextended(t::text,5));
 select * into a from delivery.attempts where org=t and worker=who and claim_key=k;
 if found then
   if a.ended_at is not null or a.deadline<=clock_timestamp() or not delivery.current_doc(t,a.version_id)
    then raise invalid_parameter_value; end if;
   select * into j from delivery.jobs where org=t and id=a.job_id and lease=a.lease
     and worker=who and deadline>clock_timestamp() for update;
   if not found then raise invalid_parameter_value; end if;
 else
   if (select count(*) from delivery.jobs where org=t and state='running')>=2 then return null; end if;
   select q.id,s.revision into target,rev from delivery.jobs q
    join evidence.documents d on d.org=q.org and d.current_version=q.version_id
    join evidence.version_state s on s.org=q.org and s.id=q.version_id
    where q.org=t and q.state in ('queued','retry_wait') and q.available_at<=clock_timestamp()
      and s.retention='retained' and s.superseded_by is null and s.processing='pending'
    order by q.available_at,q.id limit 1 for update of d,q skip locked;
   if not found then return null; end if;
   stamp:=clock_timestamp();
   update delivery.jobs set state='running',revision=revision+1,attempts=attempts+1,used=used+1,
    lease=gen_random_uuid(),worker=who,deadline=stamp+interval '120 seconds',fence=fence+1,code=null
   where org=t and id=target returning * into j;
   rev:=evidence.start_processing(t,j.version_id,rev,j.correlation_id);
   insert into delivery.attempts(org,job_id,version_id,attempt,fence,worker,lease,claim_key,state_revision,started_at,deadline)
   values(t,j.id,j.version_id,j.attempts,j.fence,who,j.lease,k,rev,stamp,j.deadline);
   perform delivery.record(t,j.event_id,j.id,who,'running',j.attempts);
 end if;
 select * into strict x from evidence.versions where org=t and id=j.version_id;
 return jsonb_build_object('job_id',j.id,'lease_id',j.lease,'attempt',j.attempts,'fence',j.fence,
    'organization_id',j.org,'version_id',j.version_id,'deadline',j.deadline,
    'generation',x.generation,'sha256',encode(x.digest,'hex'),'size_bytes',x.size_bytes);
end $$;

-- All paths use document -> job -> attempt -> evidence state. Claim and result
-- keys are separate. An exact replay reads its own receipt without republishing.
create function delivery.resolve(t uuid,jid uuid,who uuid,token uuid,v uuid,n integer,f bigint,
 generation_id text,k uuid,payload jsonb,expired boolean default false)
returns jsonb language plpgsql set search_path=pg_catalog,pg_temp as $$
declare j delivery.jobs; a delivery.attempts; problem delivery.fault; pause interval;
 result delivery.job_state; transient boolean:=false; h bytea:=sha256(convert_to(payload::text,'UTF8'));
 observed text; scan_data jsonb:=payload->'scan'; parsed jsonb:=payload->'extraction'; next_stage text;
begin
 if not delivery.active(t) then raise insufficient_privilege; end if;
 -- A superseded success keeps a redacted receipt. It cannot be published again.
 if not expired and k is not null then
   select * into a from delivery.attempts where org=t and job_id=jid and version_id=v
     and worker=who and lease=token and attempt=n and fence=f and result_key=k and result_hash=h
     and outcome='succeeded';
   if found and exists(select from evidence.versions where org=t and id=v and generation=generation_id)
   then
     return (select jsonb_build_object('job_id',jid,'status',a.outcome,'attempt',n,'correlation_id',correlation_id)
       from delivery.jobs where org=t and id=jid);
   end if;
 end if;
 if not delivery.current_doc(t,v) then raise insufficient_privilege; end if;
 select * into j from delivery.jobs where org=t and id=jid and version_id=v for update;
 if not found then raise insufficient_privilege; end if;
 select * into a from delivery.attempts where org=t and job_id=jid and lease=token
   and worker=who and attempt=n and fence=f for update;
 if not found then raise insufficient_privilege; end if;
 if not expired then
   if k is null or k=a.claim_key or payload is null or not exists(select from evidence.versions
       where org=t and id=v and generation=generation_id) then raise insufficient_privilege; end if;
   if a.ended_at is not null then
     if a.result_key is distinct from k or a.result_hash is distinct from h then raise invalid_parameter_value; end if;
     return jsonb_build_object('job_id',jid,'status',a.outcome,'attempt',n,'correlation_id',j.correlation_id);
   end if;
 end if;
 if j.state<>'running' or j.lease<>token or j.fence<>f or expired<>(j.deadline<=clock_timestamp())
 then raise invalid_parameter_value; end if;
 if expired then problem:='LEASE_EXPIRED';
 elsif payload ? 'code' then
   problem:=(payload->>'code')::delivery.fault;
   next_stage:=payload->>'stage';
   if next_stage is null or problem is null or problem not in ('STORAGE_UNAVAILABLE','SCANNER_UNAVAILABLE',
      'PARSER_TIMEOUT','MALWARE','ACTIVE_CONTENT','DIGEST_MISMATCH','INVALID_PDF','ENCRYPTED',
      'RESOURCE_LIMIT','RESULT_LIMIT','INVALID_RESULT') then raise invalid_parameter_value; end if;
 else
   next_stage:='publish';
   if (parsed->>'page_count')::integer is distinct from jsonb_array_length(payload->'pages')
      or scan_data->>'verdict' is distinct from 'clean' then raise invalid_parameter_value; end if;
   observed:=evidence.publish(t,v,a.state_revision,j.correlation_id,
     (scan_data->>'size_bytes')::bigint,decode(scan_data->>'sha256','hex'),scan_data->>'engine',
     scan_data->>'engine_version',scan_data->>'signature_version',scan_data->>'verdict',
     (parsed->>'size_bytes')::bigint,decode(parsed->>'sha256','hex'),parsed->>'parser',parsed->>'parser_version',
     array(select p->>'text' from jsonb_array_elements(payload->'pages') p));
   if observed='quarantined' then problem:='DIGEST_MISMATCH'; result:='quarantined';
   else result:='succeeded'; end if;
 end if;
 if result is null then
   transient:=problem in ('LEASE_EXPIRED','SCANNER_UNAVAILABLE','STORAGE_UNAVAILABLE','PARSER_TIMEOUT');
   if transient then pause:=delivery.backoff(j.used,null); end if;
   observed:=evidence.fail(t,v,a.state_revision,problem::text,pause is not null,j.correlation_id);
   result:=case when pause is not null then 'retry_wait' when observed='quarantined'
           then 'quarantined' else 'failed' end::delivery.job_state;
 end if;
 if not expired and clock_timestamp()>=j.deadline then raise invalid_parameter_value; end if;
 update delivery.attempts set ended_at=clock_timestamp(),outcome=result,code=problem,
    result_key=k,result_hash=h,stage=next_stage where org=t and id=a.id;
 update delivery.jobs set state=result,deadline=null,lease=null,worker=null,code=problem,
    available_at=clock_timestamp()+coalesce(pause,interval '0'),revision=revision+1,
    replayable=transient and pause is null where org=t and id=jid;
 perform delivery.record(t,j.event_id,jid,case when not expired then who end,result::text,n,problem);
 return jsonb_build_object('job_id',jid,'status',result,'attempt',n,'correlation_id',j.correlation_id);
end $$;

create function delivery.finish(t uuid,jid uuid,who uuid,token uuid,v uuid,n integer,f bigint,
 generation_id text,k uuid,payload jsonb) returns jsonb language sql security definer
 set search_path=pg_catalog,pg_temp as $$
 select delivery.resolve(t,jid,who,token,v,n,f,generation_id,k,payload,false)
$$;

create function delivery.sweep(t uuid) returns integer language plpgsql security definer
 set search_path=pg_catalog,pg_temp as $$
declare j delivery.jobs; e delivery.outbox; total integer:=0;
begin
 if not delivery.active(t) then return 0; end if;
 for e in select * from delivery.outbox where org=t and state='dispatching' and deadline<=clock_timestamp()
           order by deadline limit 100 for update skip locked loop
   perform delivery.dispatch_error(t,e.id,e.claim,null,'DISPATCH_EXPIRED');
   total:=total+1;
 end loop;
 for j in select q.* from delivery.jobs q join evidence.documents d on d.org=q.org and d.current_version=q.version_id
           where q.org=t and q.state='running' and q.deadline<=clock_timestamp()
           order by q.deadline limit 100 for update of d,q skip locked loop
   perform delivery.resolve(t,j.id,j.worker,j.lease,j.version_id,j.attempts,j.fence,null,null,null,true);
   total:=total+1;
 end loop;
 return total;
end $$;

create function delivery.retry(t uuid,who uuid,kind text,target uuid,expected bigint,why text,k uuid)
returns uuid language plpgsql security definer set search_path=pg_catalog,pg_temp as $$
declare v uuid; e delivery.outbox; j delivery.jobs; prior delivery.journal;
begin
 if not delivery.active(t) or who is null or k is null or why is null or kind is null or kind not in ('jobs','outbox')
    or why not in ('capacity_restored','dependency_restored','timeout_resolved') then raise insufficient_privilege; end if;
 perform pg_advisory_xact_lock(hashtextextended(who::text||k::text,6));
 select * into prior from delivery.journal where org=t and actor=who and request_key=k;
 if found then
   if coalesce(prior.job_id,prior.event_id)<>target or prior.reason<>why or prior.expected_revision is distinct from expected
       or (prior.job_id is null)<>(kind='outbox') then raise invalid_parameter_value; end if;
   return target;
 end if;
 if kind='jobs' then
   select version_id into v from delivery.jobs where org=t and id=target;
 else select version_id into v from delivery.outbox where org=t and id=target; end if;
 if v is null or not delivery.current_doc(t,v) then raise insufficient_privilege; end if;
 if kind='jobs' then
   update delivery.jobs set state='queued',used=0,available_at=clock_timestamp(),revision=revision+1,
     replayable=false,code=null where org=t and id=target and revision=expected and state='failed' and replayable and used=4
     returning * into j;
   if not found then raise invalid_parameter_value; end if;
   update evidence.version_state set processing='pending',revision=revision+1,scan='pending',extraction='pending',
     code=null,changed_at=clock_timestamp() where org=t and id=v and processing='failed';
   if not found then raise invalid_parameter_value; end if;
   perform delivery.record(t,j.event_id,j.id,who,'replayed',j.attempts,null,why,k,expected);
 else
   update delivery.outbox set state='pending',used=case when paused then used else 0 end,
     available_at=clock_timestamp(),revision=revision+1,paused=false,
     replayable=false,code=null where org=t and id=target and revision=expected and state='dead_letter'
     and (replayable or paused)
     returning * into e;
   if not found then raise invalid_parameter_value; end if;
   perform delivery.record(t,e.id,null,who,'replayed',e.attempts,null,why,k,expected);
 end if;
 return target;
end $$;

create function delivery.diagnostics(t uuid,kind text,filter_state text,after_id uuid,max_rows integer)
returns setof jsonb language sql stable security definer set search_path=pg_catalog,pg_temp as $$
 select jsonb_build_object('id',id,'event_id',event_id,'job_id',job_id,'correlation_id',correlation_id,
    'status',status,'code',code,'attempt',attempts,'cycle_used',used,'deadline',deadline,
    'revision',revision,'available_at',available_at,'replayable',replayable,'paused',paused)
 from (
   select id,event_id,id as job_id,correlation_id,state::text as status,code,attempts,used,deadline,revision,available_at,replayable,false as paused
    from delivery.jobs where kind='jobs' and org=t
   union all
   select id,id,job_id,correlation_id,state::text,code,attempts,used,deadline,revision,available_at,replayable,paused
    from delivery.outbox where kind='outbox' and org=t
   union all
   select id,event_id,job_id,correlation_id,action,code,attempt,0,null::timestamptz,0,occurred_at,false,false
    from delivery.journal where kind='alerts' and org=t and action in ('failed','quarantined','dead_letter')
 ) d where id>after_id and (filter_state is null or status=filter_state)
   and exists(select from trust.organizations where id=t and active)
 order by id limit greatest(1,least(max_rows,101))
$$;

grant execute on function delivery.dispatch,delivery.dispatch_error,delivery.accept,delivery.status to trust_dispatch;
grant execute on function delivery.claim,delivery.finish to trust_worker_backend;
grant execute on function delivery.sweep to trust_reaper;
grant execute on function delivery.diagnostics,delivery.retry to trust_ops;
reset role;
revoke create on schema delivery from trust_delivery;
