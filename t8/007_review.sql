-- Only the private signer role receives storage coordinates.
create schema review authorization trust_migration;
grant usage on schema review to trust_api,trust_evidence;
grant create on schema review,intake to trust_evidence;
set local role trust_migration;
create table review.grants (
 id uuid primary key default gen_random_uuid(), org uuid not null references trust.organizations,
 actor uuid not null, version_id uuid not null, request_key uuid not null,
 issued_at timestamptz not null, unique(org,id),unique(org,actor,version_id,request_key),
 foreign key(org,actor) references trust.memberships(org,id),
 foreign key(org,version_id) references evidence.versions(org,id)
);
create table review.downloads (
 id uuid primary key default gen_random_uuid(),org uuid not null references trust.organizations,
 grant_id uuid not null,correlation uuid not null,occurred_at timestamptz not null default clock_timestamp(),
 unique(org,id),foreign key(org,grant_id) references review.grants(org,id)
);
do $$
declare rel text;
begin
 foreach rel in array array['grants','downloads'] loop
   execute format('alter table review.%I enable row level security',rel);
   execute format('alter table review.%I force row level security',rel);
   execute format('create policy local_scope on review.%I to trust_evidence
    using(org::text=current_setting(''trust.org'',true)) with check(org::text=current_setting(''trust.org'',true))',rel);
 end loop;
end $$;
grant select,insert on review.grants,review.downloads to trust_evidence;
reset role;
set local role trust_evidence;
create function review.summary(t uuid,v uuid)
returns jsonb language sql stable security definer set search_path=pg_catalog,pg_temp as $$
 select jsonb_build_object('sha256',encode(x.digest,'hex'),'size_bytes',x.size_bytes,
     'acknowledged',x.acknowledged,'warning_revision',x.warning_revision)
 from evidence.versions x join evidence.version_state s using(org,id)
 where x.org=t and x.id=v and evidence.metadata(t,v) and s.extraction='succeeded'
   and (trust.access(t) in ('owner','security_admin','reviewer') or
        (trust.access(t)='contributor' and x.uploader=(select member from trust.discover() where org=t)))
$$;

create function intake.download(t uuid,doc uuid,v uuid,k uuid,corr uuid)
returns jsonb language plpgsql security definer set search_path=pg_catalog,pg_temp as $$
declare actor_id uuid:=trust.evidence_actor(t); x evidence.versions; g review.grants;
begin
 perform 1 from evidence.documents where org=t and id=doc and current_version=v for share;
 if not found then raise invalid_parameter_value; end if;
 perform 1 from evidence.version_state where org=t and id=v for share;
 if not found or not evidence.readable(t,v) then raise insufficient_privilege; end if;
 select * into strict x from evidence.versions where org=t and id=v and document_id=doc;
 insert into review.grants(org,actor,version_id,request_key,issued_at)
 values(t,actor_id,v,k,date_trunc('second',clock_timestamp())) on conflict do nothing;
 select * into strict g from review.grants where org=t and actor=actor_id and version_id=v and request_key=k;
 insert into review.downloads(org,grant_id,correlation) values(t,g.id,corr);
 return jsonb_build_object('bucket',x.bucket,'key',x.object_key,'generation',x.generation,
      'expires_at',g.issued_at+interval '60 seconds');
end $$;

create function review.audit(t uuid)
returns table(id uuid,actor uuid,action text,target_type text,target uuid,result text,
 occurred_at timestamptz,correlation uuid,service text,version_id uuid,event_id uuid,job_id uuid,attempt int)
language plpgsql stable security definer set search_path=pg_catalog,pg_temp as $$
begin
 if trust.access(t) is null or trust.access(t) not in ('owner','security_admin') then raise insufficient_privilege; end if;
 return query
 select h.id,h.actor,'evidence.'||h.action,case when h.version_id is null then 'upload' else 'version' end,
   coalesce(h.version_id,h.session_id),'recorded'::text,h.occurred_at,h.correlation,h.service,h.version_id,
   null::uuid,null::uuid,null::int
 from evidence.history h where h.org=t
 union all
 select d.id,g.actor,'evidence.download','version',g.version_id,'issued',d.occurred_at,d.correlation,null,
   g.version_id,null,null,null from review.downloads d join review.grants g on d.org=g.org and d.grant_id=g.id where d.org=t
 union all
 select o.id,null,'evidence.'||o.stage,'version',o.version_id,o.verdict,o.observed_at,h.correlation,
   'processor',o.version_id,null,null,o.attempt from evidence.observations o join evidence.history h
   on h.org=o.org and h.version_id=o.version_id and h.action='confirmed' where o.org=t and o.attempt>0;
end $$;
revoke execute on function review.audit,review.summary,intake.download from public;
grant execute on function review.audit,review.summary to trust_api;
grant execute on function intake.download to trust_intake;
reset role;
revoke create on schema review,intake from trust_evidence;
grant usage,create on schema review to trust_delivery;
grant execute on function trust.access(uuid) to trust_delivery;
set local role trust_delivery;
create function review.delivery_audit(t uuid)
returns table(id uuid,actor uuid,action text,target_type text,target uuid,result text,
 occurred_at timestamptz,correlation uuid,service text,version_id uuid,event_id uuid,job_id uuid,attempt int)
language sql stable security definer set search_path=pg_catalog,pg_temp as $$
 select j.id,j.actor,'delivery.'||j.action,case when j.job_id is null then 'event' else 'job' end,
 coalesce(j.job_id,j.event_id),coalesce(j.code::text,j.action),j.occurred_at,j.correlation_id,
 'delivery',e.version_id,j.event_id,j.job_id,j.attempt
 from delivery.journal j join delivery.outbox e on e.org=j.org and e.id=j.event_id
 where j.org=t and trust.access(t) in ('owner','security_admin')
$$;
revoke execute on function review.delivery_audit from public;
grant execute on function review.delivery_audit to trust_api;
reset role;
revoke create on schema review from trust_delivery;
