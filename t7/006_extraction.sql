grant create on schema delivery to trust_delivery;
grant insert on evidence.observations to trust_delivery;
create policy measured_failure on evidence.observations for insert to trust_delivery
 with check(org::text=current_setting('trust.org',true) and stage in ('scan','parse'));
set local role trust_delivery;
create function delivery.claim_bound(t uuid,who uuid,k uuid)
returns jsonb language plpgsql security definer set search_path=pg_catalog,pg_temp as $$
declare lease jsonb:=delivery.claim(t,who,k);
 coords jsonb;
begin
 if lease is null then return null; end if;
 select jsonb_build_object('bucket',v.bucket,'object_key',v.object_key) into strict coords
 from evidence.versions v where v.org=t and v.id=(lease->>'version_id')::uuid and v.generation=lease->>'generation';
 return lease||coords;
end $$;
grant execute on function delivery.claim_bound to trust_worker_backend;

create function delivery.observe_failure(t uuid,v uuid,n integer,scan_data jsonb,parsed jsonb)
returns boolean language plpgsql set search_path=pg_catalog,pg_temp as $$
declare original evidence.versions; bad boolean:=false; mismatch boolean; m jsonb;
begin
 select * into strict original from evidence.versions where org=t and id=v;
 for m in select value from jsonb_array_elements(jsonb_build_array(scan_data,parsed)) where value<>'null'::jsonb loop
   mismatch:=((m->>'size_bytes')::bigint,decode(m->>'sha256','hex')) is distinct from
             (original.size_bytes,original.digest);
   bad:=bad or mismatch;
   insert into evidence.observations(org,version_id,attempt,stage,size_bytes,digest,tool,tool_version,signatures,verdict)
    values(t,v,n,case when m ? 'engine' then 'scan' else 'parse' end,
           (m->>'size_bytes')::bigint,decode(m->>'sha256','hex'),coalesce(m->>'engine',m->>'parser'),
           coalesce(m->>'engine_version',m->>'parser_version'),m->>'signature_version',
           case when mismatch then 'mismatch' else coalesce(m->>'verdict','parsed') end);
 end loop;
 return bad;
end $$;
revoke execute on function delivery.claim_bound,delivery.observe_failure from public;
reset role;
revoke create on schema delivery from trust_delivery;
