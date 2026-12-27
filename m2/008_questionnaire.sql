create role survey_lab nologin;
create role survey_writer nologin;
create schema survey authorization trust_migration;
grant usage on schema survey,trust to survey_lab,survey_writer;
grant execute on function trust.discover(),trust.access(uuid) to survey_lab,survey_writer;
set local search_path=survey,pg_catalog;

create table forms(
 org uuid references trust.organizations, id uuid, title text not null check(length(trim(title)) between 1 and 256),
 phase text not null check(phase in ('created','uploaded','mapping_required','extracting','needs_review','archived')),
 prior text, rev int not null check(rev>0), file_no int, map_no int, result uuid,
 primary key(org,id)
);
create table files(
 org uuid, form uuid, n int, bucket text not null, object_key text not null,
 generation text not null check(lower(trim(generation)) not in ('','null')),
 digest bytea not null check(octet_length(digest)=32),
 bytes int not null check(bytes between 1 and 10485760),
 kind text not null check(kind in ('xlsx','csv','pdf')),
 primary key(org,form,n), foreign key(org,form) references forms,
 unique(org,bucket,object_key), check(trim(bucket)<>'' and trim(object_key)<>'')
);
create table sources(
 org uuid, form uuid, file_no int, pos int check(pos between 1 and 100),
 label text not null check(length(trim(label)) between 1 and 128),
 primary key(org,form,file_no,pos),foreign key(org,form,file_no) references files
);
create table mappings(
 org uuid, form uuid, file_no int, n int, spec jsonb not null
 check(jsonb_typeof(spec)='object' and spec<>'{}' and octet_length(spec::text)<=8192),
 primary key(org,form,file_no,n),foreign key(org,form,file_no) references files
);
create table results(
 org uuid,form uuid,file_no int,map_no int,job uuid,
 fingerprint bytea not null check(octet_length(fingerprint)=32),
 primary key(org,form,file_no,job),unique(org,job),unique(org,form,file_no,map_no),
 foreign key(org,form,file_no,map_no) references mappings
);
alter table forms add foreign key(org,id,file_no) references files,
 add foreign key(org,id,file_no,map_no) references mappings,
 add foreign key(org,id,file_no,result) references results;
create table questions(
 org uuid,form uuid,file_no int,job uuid, id uuid,source_pos int not null,
 ordinal int not null check(ordinal between 1 and 100),
 original text not null check(length(trim(original)) between 1 and 8192),
 locator jsonb not null check(jsonb_typeof(locator)='object' and locator<>'{}' and octet_length(locator::text)<=1024),
 confidence numeric not null check(confidence between 0 and 1), uncertain boolean not null,
 primary key(org,job,id),unique(org,id),unique(org,job,ordinal),
 foreign key(org,form,file_no,job) references results,
 foreign key(org,form,file_no,source_pos) references sources
);
create table revisions(
 org uuid,job uuid,question uuid,n int check(n>0),body text not null check(length(trim(body)) between 1 and 8192),
 category text not null check(length(category)<=128), response text not null check(response in ('text','boolean','single','multiple','number','date','attachment','custom','unknown')),
 required boolean not null,instructions text not null check(length(instructions)<=2048),
 options jsonb not null check(jsonb_typeof(options)='array' and octet_length(options::text)<=4096),
 primary key(org,job,question,n),foreign key(org,job,question) references questions
);
create table duplicates(
 org uuid,job uuid,a uuid,b uuid,check(a<b),primary key(org,job,a,b),
 foreign key(org,job,a) references questions,foreign key(org,job,b) references questions
);
create table dispositions(
 reason text not null check(length(trim(reason)) between 1 and 512),
 org uuid,job uuid,a uuid,b uuid,decision text not null check(decision in ('confirm','dismiss')),
 primary key(org,job,a,b),foreign key(org,job,a,b) references duplicates
);
create table layouts(
 org uuid, form uuid, rev int, job uuid not null, items jsonb not null
 check(jsonb_typeof(items)='array' and jsonb_array_length(items) between 1 and 100),
 primary key(org,form,rev), foreign key(org,form) references forms,
 foreign key(org,job) references results(org,job)
);
create table events(
 org uuid,form uuid,rev int,operation uuid not null, actor uuid not null,
 action text not null,target uuid not null,digest bytea not null,at timestamptz not null default clock_timestamp(),
 primary key(org,form,rev),unique(org,operation),
 foreign key(org,form) references forms,foreign key(org,actor) references trust.memberships(org,id)
);
do $$
declare r text;
begin
 foreach r in array array['forms','files','sources','mappings','results','questions','revisions','duplicates','dispositions','events','layouts'] loop
  execute format('alter table survey.%I enable row level security',r);
  execute format('alter table survey.%I force row level security',r);
  execute format('create policy scoped on survey.%I to survey_lab,survey_writer using (trust.access(org) in (''owner'',''security_admin''))',r);
 end loop;
end$$;
grant select on all tables in schema survey to survey_lab,survey_writer;
grant insert on all tables in schema survey to survey_writer;
grant update on forms to survey_writer;

create function survey.apply(t uuid,f uuid,k uuid,expected int,op text,p jsonb)
returns int language plpgsql security definer set search_path=pg_catalog,survey,pg_temp as $$
declare
 m uuid; h bytea; old events; s forms; x jsonb; i int; q uuid; a uuid; b uuid;
 target_id uuid:=f; seq int; fmt text;
begin
 select member into m from trust.discover() where org=t and trust.access(t) in ('owner','security_admin');
 if m is null then raise exception 'denied' using errcode='42501'; end if;
 if k is null or f is null or expected is null or op is null or jsonb_typeof(p) is distinct from 'object'
    or octet_length(p::text)>2097152 then raise exception 'invalid operation'; end if;
 perform pg_advisory_xact_lock(hashtextextended(t::text||f::text,0));
 h:=sha256(convert_to(jsonb_build_array(f,expected,op,p)::text,'UTF8'));
 select * into old from events where org=t and operation=k;
 if found then
   if old.actor<>m or old.digest<>h then raise exception 'replay conflict'; end if;
   return old.rev;
 end if;
 if op='create' and expected=0 then
   insert into forms(org,id,title,phase,rev) values(t,f,p->>'title','created',1);
 else
   select * into s from forms where org=t and id=f for update;
   if not found or s.rev<>expected then raise exception 'revision conflict'; end if;
   if op='restore' and s.phase='archived' then
     s.phase:=s.prior; s.prior:=null;
   elsif s.phase='archived' then raise exception 'archived';
   elsif op='archive' and s.phase<>'extracting' then
     s.prior:=s.phase; s.phase:='archived';
   elsif op='import' and s.phase<>'extracting' then
     s.file_no:=coalesce(s.file_no,0)+1; s.map_no:=null; s.result:=null;
     fmt:=p->>'format';
     insert into files values(t,f,s.file_no,p->>'bucket',p->>'key',p->>'generation',
       decode(p->>'sha256','hex'),(p->>'bytes')::int,fmt);
     if coalesce(jsonb_array_length(p->'sources'),0) not between 1 and
        (case fmt when 'csv' then 1 when 'xlsx' then 10 else 100 end) then raise exception 'source count'; end if;
     insert into sources select t,f,s.file_no,n,label from jsonb_array_elements_text(p->'sources') with ordinality v(label,n);
     s.phase:=case when fmt='pdf' then 'uploaded' else 'mapping_required' end;
   elsif op='map' and s.phase in ('uploaded','mapping_required','needs_review') then
     s.map_no:=coalesce(s.map_no,0)+1; s.result:=null;
     insert into mappings values(t,f,s.file_no,s.map_no,p->'mapping');
     s.phase:='extracting';
   elsif op='publish' and s.phase='extracting' then
     s.result:=k; target_id:=k;
     insert into results values(t,f,s.file_no,s.map_no,k,h);
     if coalesce(jsonb_array_length(p->'questions'),0) not between 1 and 100 then raise exception 'question count'; end if;
     i:=0;
     for x in select value from jsonb_array_elements(p->'questions') loop
       i:=i+1; q:=(x->>'id')::uuid;
       insert into questions values(t,f,s.file_no,k,q,(x->>'source')::int,i,x->>'text',x->'locator',
          (x->>'confidence')::numeric,(x->>'uncertain')::boolean);
       insert into revisions values(t,k,q,1,x->>'text',x->>'category',x->>'response',
          (x->>'required')::boolean,x->>'instructions',x->'options');
     end loop;
     s.phase:='needs_review';
   elsif op='correct' and s.phase='needs_review' then
     q:=(p->>'id')::uuid; target_id:=q;
     select max(n) into seq from revisions where org=t and job=s.result and question=q;
     if seq is null or seq is distinct from (p->>'expected')::int then raise exception 'stale correction'; end if;
     insert into revisions values(t,s.result,q,seq+1,p->>'text',p->>'category',p->>'response',
       (p->>'required')::boolean,p->>'instructions',p->'options');
   elsif op in ('add','split','merge','move','exclude','edit') and s.phase='needs_review' then
     if exists(select 1 from jsonb_array_elements(p->'items') el
       where nullif(trim(el->>'text'),'') is null or length(el->>'text')>8192
         or el->>'id' is null or jsonb_typeof(el->'sources') is distinct from 'array')
       or (select count(distinct (el->>'id')::uuid) from jsonb_array_elements(p->'items') el)
          <>jsonb_array_length(p->'items')
       or exists(select 1 from jsonb_array_elements(p->'items') el,
           lateral jsonb_array_elements_text(el->'sources') src(value)
           where not exists(select from questions where org=t and job=s.result and id=src.value::uuid))
       or exists(select from questions where org=t and job=s.result and not exists(
           select from jsonb_array_elements(p->'items') el where (el->'sources') ? id::text))
       then raise exception 'invalid lineage'; end if;
     insert into layouts values(t,f,expected+1,s.result,p->'items');
   elsif op in ('suggest','decide') and s.phase='needs_review' then
     a:=(p->>'a')::uuid; b:=(p->>'b')::uuid; target_id:=a;
     if op='suggest' then insert into duplicates values(t,s.result,a,b);
     else insert into dispositions values(p->>'reason',t,s.result,a,b,p->>'decision'); end if;
   else raise exception 'invalid transition'; end if;
   update forms set phase=s.phase,prior=s.prior,rev=expected+1,file_no=s.file_no,map_no=s.map_no,result=s.result
     where org=t and id=f;
 end if;
 insert into events(org,form,rev,operation,actor,action,target,digest)
 values(t,f,expected+1,k,m,op,target_id,h);
 return expected+1;
end$$;
alter function survey.apply owner to survey_writer;
revoke all on function survey.apply from public;
grant execute on function survey.apply to survey_lab;
reset search_path;
