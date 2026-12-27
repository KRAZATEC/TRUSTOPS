-- T4. No login can assume the routine owner. Backend-only routines remain
-- ungranted until storage verification and durable leases are wired in.
create role trust_evidence nologin;
create schema evidence authorization trust_migration;
set local role trust_migration;
set local search_path=evidence,pg_catalog;
grant usage on schema evidence to trust_api,trust_evidence;
grant create on schema evidence to trust_evidence;
grant usage on schema trust to trust_evidence;
reset role;
grant execute on function trust.access(uuid),trust.discover() to trust_evidence;
set local role trust_migration;

create table documents (
 id uuid primary key default gen_random_uuid(), org uuid not null references trust.organizations,
 title text not null check(length(trim(title)) between 1 and 512),
 category text not null check(length(trim(category)) between 1 and 128),
 sensitivity text not null check(sensitivity in ('confidential','restricted')),
 creator uuid not null, owner_id uuid not null, current_version uuid,
 created_at timestamptz not null default clock_timestamp(),
 unique(org,id), foreign key(org,creator) references trust.memberships(org,id),
 foreign key(org,owner_id) references trust.memberships(org,id)
);
create index documents_created on documents(org,created_at,id);

create table upload_sessions (
 id uuid primary key, org uuid not null references trust.organizations,
 document_id uuid not null, uploader uuid not null,
 candidate uuid not null unique default gen_random_uuid(), predecessor uuid,
 bucket text not null check(length(trim(bucket)) between 1 and 128),
 object_key uuid not null unique default gen_random_uuid(),
 filename text not null check(length(trim(filename)) between 1 and 512),
 declared_type text not null check(declared_type='application/pdf'),
 size_bytes bigint not null check(size_bytes between 1 and 10485760),
 digest bytea not null check(octet_length(digest)=32),
 effective_on date not null, review_due date, expires_on date,
 reserved_at timestamptz not null, deadline timestamptz not null,
 state text not null default 'reserved' check(state in
   ('reserved','confirmed','cancelled','expired','stale','quarantined')),
 confirmed_version uuid, request_digest bytea not null check(octet_length(request_digest)=32),
 check(review_due>effective_on and expires_on>effective_on),
 check(deadline=reserved_at+interval '15 minutes'),
 check((state='confirmed')=(confirmed_version is not null)),
 check(confirmed_version=candidate and candidate<>predecessor),
 unique(org,id), unique(org,document_id,id,candidate,uploader,bucket,object_key,size_bytes,digest),
 foreign key(org,document_id) references documents(org,id),
 foreign key(org,uploader) references trust.memberships(org,id)
);
create index session_quota on upload_sessions(org,reserved_at);
create index open_uploads on upload_sessions(org,deadline) where state='reserved';

create table versions (
 id uuid primary key, org uuid not null references trust.organizations,
 document_id uuid not null, session_id uuid not null unique, uploader uuid not null,
 number integer not null check(number>0), predecessor uuid,
 acknowledged boolean not null, warning_revision integer,
 bucket text not null, object_key uuid not null unique, generation text not null
   check(octet_length(generation) between 1 and 1024 and lower(trim(generation)) not in ('','null')),
 size_bytes bigint not null check(size_bytes between 1 and 10485760),
 digest bytea not null check(octet_length(digest)=32),
 filename text not null, effective_on date not null, review_due date, expires_on date,
 confirmed_at timestamptz not null default clock_timestamp(),
 check(review_due>effective_on and expires_on>effective_on),
 check((number=1 and predecessor is null and not acknowledged and warning_revision is null)
    or (number>1 and predecessor is not null and predecessor<>id and acknowledged
        and warning_revision is not distinct from 1)),
 unique(org,id), unique(org,document_id,id), unique(org,document_id,number),
 unique(bucket,object_key,generation), unique(org,predecessor),
 foreign key(org,document_id,predecessor) references versions(org,document_id,id),
 foreign key(org,document_id,session_id,id,uploader,bucket,object_key,size_bytes,digest)
   references upload_sessions(org,document_id,id,candidate,uploader,bucket,object_key,size_bytes,digest),
 foreign key(org,uploader) references trust.memberships(org,id)
);
alter table documents add foreign key(org,id,current_version) references versions(org,document_id,id);
alter table upload_sessions
 add foreign key(org,document_id,predecessor) references versions(org,document_id,id),
 add foreign key(org,document_id,confirmed_version) references versions(org,document_id,id);

create table items (
 id uuid primary key, org uuid not null references trust.organizations,
 created_at timestamptz not null default clock_timestamp(), unique(org,id),
 foreign key(org,id) references versions(org,id) deferrable initially deferred
);
alter table versions add foreign key(org,id) references items(org,id) deferrable initially deferred;

create table version_state (
 id uuid primary key, org uuid not null references trust.organizations,
 revision bigint not null default 1 check(revision>0),
 attempt integer not null default 0 check(attempt>=0),
 processing text not null default 'pending' check(processing in
   ('pending','processing','needs_review','approved','rejected','failed','quarantined')),
 scan text not null default 'pending' check(scan in ('pending','clean','error','infected','integrity_error')),
 extraction text not null default 'pending' check(extraction in
   ('pending','timeout','failed','blocked','discarded','succeeded','no_text')),
 review text not null default 'blocked' check(review in ('blocked','pending','approved','rejected')),
 retention text not null default 'retained' check(retention in ('retained','deletion_pending','restoring','deleted')),
 held boolean not null default false, superseded_by uuid,
 page_count integer check(page_count between 1 and 100),
 code text check(code in ('NO_TEXT','STORAGE_UNAVAILABLE','SCANNER_UNAVAILABLE','PARSER_TIMEOUT',
   'LEASE_EXPIRED','MALWARE','ACTIVE_CONTENT','DIGEST_MISMATCH','INVALID_PDF','ENCRYPTED',
   'RESOURCE_LIMIT','RESULT_LIMIT','INVALID_RESULT')),
 changed_at timestamptz not null default clock_timestamp(), unique(org,id),
 foreign key(org,id) references items(org,id) deferrable initially deferred,
 foreign key(org,superseded_by) references versions(org,id),
 check(id<>superseded_by), check(not held or retention<>'deleted'),
 check((extraction in ('succeeded','no_text'))=(page_count is not null)),
 check((review<>'blocked')=(extraction='succeeded')),
 check((code is not distinct from 'NO_TEXT')=(extraction='no_text')),
 check((processing='approved')=(review='approved') and (processing='rejected')=(review='rejected')),
 check(case processing
  when 'pending' then review='blocked' and extraction in ('pending','timeout') and scan in ('pending','error','clean')
  when 'processing' then attempt>0 and scan='pending' and extraction='pending' and code is null
  when 'failed' then review='blocked' and code is not null and extraction in ('failed','timeout','blocked','pending')
  when 'quarantined' then review='blocked' and code is not null and code in ('MALWARE','DIGEST_MISMATCH','ACTIVE_CONTENT')
       and extraction in ('blocked','discarded')
  else scan='clean' and extraction in ('succeeded','no_text') and
      ((processing='needs_review' and review in ('pending','blocked')) or processing=review)
 end)
);
alter table items add foreign key(org,id) references version_state(org,id) deferrable initially deferred;

create table observations (
 id uuid primary key default gen_random_uuid(), org uuid not null references trust.organizations,
 version_id uuid not null, attempt integer not null check(attempt>=0),
 stage text not null check(stage in ('confirm','scan','parse')),
 size_bytes bigint not null check(size_bytes>=0), digest bytea not null check(octet_length(digest)=32),
 tool text not null check(tool collate "C" ~ '^[ -~]{1,128}$'),
 tool_version text not null check(tool_version collate "C" ~ '^[ -~]{1,128}$'),
 signatures text check(signatures collate "C" ~ '^[ -~]{1,128}$'),
 verdict text not null check(verdict in ('verified','clean','infected','parsed','mismatch','failed')),
 detected_mime text check(length(detected_mime) between 1 and 128),
 observed_at timestamptz not null default clock_timestamp(),
 check((stage='confirm')=(attempt=0)), check((stage='scan')=(signatures is not null)),
 unique(org,id), unique(org,version_id,attempt,stage),
 foreign key(org,version_id) references versions(org,id)
);

-- The server encoding is fixed for the lifetime of this UTF-8 database.
create function content_digest(body text) returns bytea
language sql immutable strict parallel safe set search_path=pg_catalog,pg_temp
as $$ select sha256(convert_to(body,'UTF8')) $$;
grant execute on function content_digest to trust_evidence;
create table pages (
 id uuid primary key default gen_random_uuid(), org uuid not null references trust.organizations,
 version_id uuid not null, page_number integer not null check(page_number between 1 and 100),
 body text not null check(char_length(body)<=100000),
 blank boolean generated always as (btrim(body,U&'\0009\000A\000B\000C\000D\0020\0085\00A0\1680\2000\2001\2002\2003\2004\2005\2006\2007\2008\2009\200A\2028\2029\202F\205F\3000')='') stored,
 digest bytea generated always as (content_digest(body)) stored,
 unique(org,id), unique(org,version_id,page_number),
 foreign key(org,version_id) references versions(org,id)
);
create table chunks (
 id uuid primary key default gen_random_uuid(), org uuid not null references trust.organizations,
 version_id uuid not null, item_id uuid not null, page_number integer not null,
 chunk_index integer not null check(chunk_index between 0 and 1099),
 start_offset integer not null check(start_offset between 0 and 98000 and start_offset%2000=0),
 end_offset integer not null, body text not null,
 digest bytea generated always as (content_digest(body)) stored,
 check(item_id=version_id), check(end_offset-start_offset between 1 and 2000
       and char_length(body)=end_offset-start_offset),
 unique(org,id), unique(org,version_id,chunk_index), unique(org,version_id,page_number,start_offset),
 foreign key(org,item_id) references items(org,id),
 foreign key(org,version_id,page_number) references pages(org,version_id,page_number)
);
create table decisions (
 id uuid primary key, org uuid not null references trust.organizations,
 item_id uuid not null, version_id uuid not null check(version_id=item_id),
 reviewer uuid not null, outcome text not null check(outcome in ('approved','rejected')),
 reason text not null check(length(trim(reason)) between 1 and 2000),
 expected_revision bigint not null check(expected_revision>0),
 decided_at timestamptz not null default clock_timestamp(),
 unique(org,id), unique(org,item_id),
 foreign key(org,item_id) references items(org,id),
 foreign key(org,version_id) references versions(org,id),
 foreign key(org,reviewer) references trust.memberships(org,id)
);
create table history (
 id uuid primary key default gen_random_uuid(), org uuid not null references trust.organizations,
 actor uuid, service text check(service in ('processor','backend','lifecycle')),
 action text not null check(action in ('reserve','cancelled','expired','stale','quarantined','confirmed',
   'superseded','processing','retry','failed','published','no_text','approved','rejected','deletion_pending','restoring')),
 session_id uuid, version_id uuid, revision bigint check(revision>0),
 correlation uuid not null, occurred_at timestamptz not null default clock_timestamp(),
 check(num_nonnulls(actor,service)=1), check(num_nonnulls(session_id,version_id)=1),
 unique(org,id), foreign key(org,actor) references trust.memberships(org,id),
 foreign key(org,session_id) references upload_sessions(org,id),
 foreign key(org,version_id) references versions(org,id)
);
create index history_time on history(org,occurred_at,id);

do $$
declare rel text;
begin
 foreach rel in array array['documents','upload_sessions','versions','items','version_state',
                             'observations','pages','chunks','decisions','history'] loop
   execute format('alter table evidence.%I enable row level security',rel);
   execute format('alter table evidence.%I force row level security',rel);
   execute format('create policy local_scope on evidence.%I to trust_evidence
      using (org::text=current_setting(''trust.org'',true))
      with check (org::text=current_setting(''trust.org'',true))',rel);
 end loop;
end $$;
grant select,insert on all tables in schema evidence to trust_evidence;
grant update(current_version) on documents to trust_evidence;
grant update(state,confirmed_version) on upload_sessions to trust_evidence;
grant update on version_state to trust_evidence;
reset role;
reset search_path;

-- A lock shared by evidence mutations excludes concurrent workspace revocations.
grant create on schema trust to trust_entry;
set local role trust_entry;
create function trust.evidence_actor(t uuid, owner_id uuid default null)
returns uuid language plpgsql security definer set search_path=pg_catalog,pg_temp as $$
declare mid uuid;
begin
 if current_setting('transaction_isolation')<>'read committed' or
    t::text is distinct from current_setting('trust.org',true) then raise insufficient_privilege; end if;
 perform 1 from trust.organizations where id=t and active for share;
 if not found then raise insufficient_privilege; end if;
 select m.id into mid from trust.memberships m join trust.users u on u.id=m.user_id
 where m.org=t and u.id=trust.actor() and u.active and m.state='active' for share of m,u;
 if mid is null or (owner_id is not null and not exists(
    select from trust.memberships m join trust.users u on u.id=m.user_id
    where m.org=t and m.id=owner_id and m.state='active' and u.active)) then
    raise insufficient_privilege;
 end if;
 return mid;
end $$;
revoke execute on function trust.evidence_actor from public;
grant execute on function trust.evidence_actor to trust_evidence;
reset role;
revoke create on schema trust from trust_entry;
set local role trust_evidence;
alter default privileges revoke execute on functions from public;

create function evidence.reserve(t uuid, sid uuid, corr uuid, doc uuid, prior uuid, owner_id uuid,
  title text, category text, sensitivity text, bucket text, filename text, mime text, bytes bigint,
  digest bytea, effective date, due date default null, expiry date default null)
returns table(document_id uuid, candidate uuid, deadline timestamptz)
language plpgsql security definer set search_path=pg_catalog,pg_temp as $$
declare
 actor uuid:=trust.evidence_actor(t,owner_id);
 r trust.member_role:=trust.access(t);
 d evidence.documents;
 s evidence.upload_sessions;
 stamp timestamptz;
 h bytea;
begin
 if r='viewer' or (r='contributor' and sensitivity='restricted') or
    ((doc is null)<>(prior is null)) or (doc is not null and r not in ('owner','security_admin'))
 then raise insufficient_privilege; end if;
 h:=sha256(textsend(jsonb_build_array(doc,prior,owner_id,title,category,sensitivity,bucket,filename,
     mime,bytes,encode(digest,'hex'),effective,due,expiry)::text));
 perform pg_advisory_xact_lock(hashtextextended(t::text,4));
 stamp:=clock_timestamp();
 select * into s from evidence.upload_sessions u where u.org=t and u.id=sid;
 if found then
   if s.uploader<>actor or s.request_digest<>h then raise invalid_parameter_value; end if;
   return query select s.document_id,s.candidate,s.deadline;
   return;
 end if;
 if (select count(*) from evidence.upload_sessions u where u.org=t and u.reserved_at>stamp-interval '1 minute')>=10
    or (select coalesce(sum(u.size_bytes),0) from evidence.upload_sessions u
        where u.org=t and u.state='reserved' and u.deadline>stamp)+bytes>104857600
 then raise exception 'upload quota exceeded' using errcode='54000'; end if;
 if doc is null then
   insert into evidence.documents(org,creator,owner_id,title,category,sensitivity)
   values(t,actor,owner_id,title,category,sensitivity) returning * into d;
 else
   select * into d from evidence.documents x where x.org=t and x.id=doc for update;
   if not found or d.current_version is distinct from prior or
     (d.owner_id,d.title,d.category,d.sensitivity) is distinct from (owner_id,title,category,sensitivity)
     or not exists(select from evidence.version_state v where v.org=t and v.id=prior and v.retention='retained')
     then raise invalid_parameter_value; end if;
 end if;
 insert into evidence.upload_sessions(id,org,document_id,uploader,predecessor,bucket,filename,declared_type,
   size_bytes,digest,effective_on,review_due,expires_on,reserved_at,deadline,request_digest)
 values(sid,t,d.id,actor,prior,bucket,filename,mime,bytes,digest,effective,due,expiry,stamp,
        stamp+interval '15 minutes',h) returning * into s;
 insert into evidence.history(org,actor,action,session_id,correlation) values(t,actor,'reserve',sid,corr);
 return query select d.id,s.candidate,s.deadline;
end $$;

-- Return terminal outcomes to the caller so it can commit the isolation audit
-- before mapping the outcome to an HTTP status. No provider calls under lock.
create function evidence.confirm(t uuid, doc uuid, sid uuid, candidate uuid, prior uuid, ack boolean,
 generation text, bytes bigint, digest bytea, corr uuid, cancel boolean default false)
returns text language plpgsql security definer set search_path=pg_catalog,pg_temp as $$
declare
 actor uuid:=trust.evidence_actor(t);
 r trust.member_role:=trust.access(t);
 d evidence.documents;
 s evidence.upload_sessions;
 outcome text;
 n integer:=1;
 rev bigint;
begin
 select * into d from evidence.documents where org=t and id=doc for update;
 if not found or r='viewer' or (d.sensitivity='restricted' and r='contributor') then raise insufficient_privilege; end if;
 select * into s from evidence.upload_sessions u where u.org=t and u.document_id=doc and u.id=sid for update;
 if not found or s.uploader<>actor or s.candidate is distinct from candidate or
    (s.predecessor is not null and r not in ('owner','security_admin')) then raise insufficient_privilege; end if;
 if not cancel and (s.predecessor is distinct from prior or ack is distinct from (prior is not null))
    then raise invalid_parameter_value; end if;
 if s.state<>'reserved' then return s.state; end if;
 if clock_timestamp()>=s.deadline then outcome:='expired';
 elsif cancel then outcome:='cancelled';
 elsif d.current_version is distinct from prior then outcome:='stale';
 elsif generation is null or lower(trim(generation)) in ('','null') or octet_length(generation)>1024
       or s.size_bytes is distinct from bytes or s.digest is distinct from digest then outcome:='quarantined';
 else outcome:='confirmed';
 end if;
 if outcome<>'confirmed' then
   update evidence.upload_sessions set state=outcome where org=t and id=sid;
   insert into evidence.history(org,actor,action,session_id,correlation) values(t,actor,outcome,sid,corr);
   return outcome;
 end if;
 if prior is not null then
   select v.number+1 into strict n from evidence.versions v join evidence.version_state x using(org,id)
    where v.org=t and v.id=prior and x.retention='retained' and x.superseded_by is null for update of x;
 end if;
 insert into evidence.versions(id,org,document_id,session_id,uploader,number,predecessor,acknowledged,
   warning_revision,bucket,object_key,generation,size_bytes,digest,filename,effective_on,review_due,expires_on)
 values(candidate,t,doc,sid,actor,n,prior,ack,case when ack then 1 end,s.bucket,s.object_key,
    generation,bytes,digest,s.filename,s.effective_on,s.review_due,s.expires_on);
 insert into evidence.items(org,id) values(t,candidate);
 insert into evidence.version_state(org,id) values(t,candidate);
 insert into evidence.observations(org,version_id,attempt,stage,size_bytes,digest,tool,tool_version,verdict)
 values(t,candidate,0,'confirm',bytes,digest,'backend','v1','verified');
 if prior is not null then
   update evidence.version_state set superseded_by=candidate,revision=revision+1,changed_at=clock_timestamp()
    where org=t and id=prior returning revision into rev;
   insert into evidence.history(org,actor,action,version_id,revision,correlation)
    values(t,actor,'superseded',prior,rev,corr);
 end if;
 update evidence.documents set current_version=candidate where org=t and id=doc;
 update evidence.upload_sessions set state='confirmed',confirmed_version=s.candidate where org=t and id=sid;
 insert into evidence.history(org,actor,action,version_id,revision,correlation)
 values(t,actor,'confirmed',candidate,1,corr);
 return outcome;
end $$;
-- All state writers serialize on the same document before locking its state.
create function evidence.lock_current(t uuid,v uuid,expected bigint)
returns evidence.version_state language plpgsql set search_path=pg_catalog,pg_temp as $$
declare s evidence.version_state;
begin
 if current_setting('transaction_isolation')<>'read committed' then raise invalid_transaction_state; end if;
 perform 1 from evidence.documents d where d.org=t and d.current_version=v for update;
 if not found then raise invalid_parameter_value; end if;
 select * into s from evidence.version_state where org=t and id=v for update;
 if not found or s.revision is distinct from expected or s.retention<>'retained' or s.superseded_by is not null
 then raise invalid_parameter_value; end if;
 return s;
end $$;

create function evidence.start_processing(t uuid,v uuid,expected bigint,corr uuid)
returns bigint language plpgsql security definer set search_path=pg_catalog,pg_temp as $$
declare s evidence.version_state:=evidence.lock_current(t,v,expected);
begin
 if s.processing<>'pending' then raise invalid_parameter_value; end if;
 update evidence.version_state set processing='processing',revision=revision+1,attempt=attempt+1,
    scan='pending',extraction='pending',code=null,changed_at=clock_timestamp()
 where org=t and id=v;
 insert into evidence.history(org,service,action,version_id,revision,correlation)
 values(t,'processor','processing',v,expected+1,corr);
 return expected+1;
end $$;

create function evidence.fail(t uuid,v uuid,expected bigint,problem text,retry boolean,corr uuid)
returns text language plpgsql security definer set search_path=pg_catalog,pg_temp as $$
declare s evidence.version_state:=evidence.lock_current(t,v,expected);
 result text;
begin
 if s.processing<>'processing' or problem is null or problem='NO_TEXT' or retry is null or
   (retry and problem not in ('SCANNER_UNAVAILABLE','STORAGE_UNAVAILABLE','PARSER_TIMEOUT','LEASE_EXPIRED'))
 then raise invalid_parameter_value; end if;
 result:=case when retry then 'pending'
              when problem in ('DIGEST_MISMATCH','MALWARE','ACTIVE_CONTENT') then 'quarantined' else 'failed' end;
 update evidence.version_state set revision=revision+1,processing=result,code=problem,
   scan=case problem when 'SCANNER_UNAVAILABLE' then 'error' when 'MALWARE' then 'infected'
     when 'DIGEST_MISMATCH' then 'integrity_error' when 'ACTIVE_CONTENT' then 'clean'
     when 'PARSER_TIMEOUT' then 'clean' else 'pending' end,
   extraction=case when problem='PARSER_TIMEOUT' then 'timeout'
     when problem in ('STORAGE_UNAVAILABLE','SCANNER_UNAVAILABLE','LEASE_EXPIRED') then 'pending'
     when problem='ACTIVE_CONTENT' then 'discarded' when result='quarantined' then 'blocked' else 'failed' end,
   changed_at=clock_timestamp() where org=t and id=v;
 insert into evidence.history(org,service,action,version_id,revision,correlation)
 values(t,'processor',case when retry then 'retry' else result end,v,expected+1,corr);
 return result;
end $$;

-- The trusted backend supplies measured stage data. T5 must validate the durable
-- lease and T7 must validate the wire envelope and approved binaries first.
create function evidence.publish(t uuid,v uuid,expected bigint,corr uuid,
 scan_bytes bigint,scan_digest bytea,engine text,engine_version text,signature_version text,verdict text,
 parse_bytes bigint,parse_digest bytea,parser text,parser_version text,page_text text[])
returns text language plpgsql security definer set search_path=pg_catalog,pg_temp as $$
declare
 s evidence.version_state:=evidence.lock_current(t,v,expected);
 original evidence.versions;
 mismatch boolean;
 searchable boolean;
 count_pages integer:=cardinality(page_text);
begin
 if s.processing<>'processing' or verdict is null or verdict not in ('clean','infected')
 then raise invalid_parameter_value; end if;
 select * into strict original from evidence.versions where org=t and id=v;
 mismatch:=(scan_bytes,scan_digest) is distinct from (original.size_bytes,original.digest);
 insert into evidence.observations(org,version_id,attempt,stage,size_bytes,digest,tool,tool_version,signatures,verdict)
 values(t,v,s.attempt,'scan',scan_bytes,scan_digest,engine,engine_version,signature_version,
     case when mismatch then 'mismatch' else verdict end);
 if mismatch then return evidence.fail(t,v,expected,'DIGEST_MISMATCH',false,corr); end if;
 if verdict='infected' then return evidence.fail(t,v,expected,'MALWARE',false,corr); end if;
 mismatch:=(parse_bytes,parse_digest) is distinct from (original.size_bytes,original.digest);
 insert into evidence.observations(org,version_id,attempt,stage,size_bytes,digest,tool,tool_version,verdict,detected_mime)
 values(t,v,s.attempt,'parse',parse_bytes,parse_digest,parser,parser_version,
     case when mismatch then 'mismatch' else 'parsed' end,'application/pdf');
 if mismatch then return evidence.fail(t,v,expected,'DIGEST_MISMATCH',false,corr); end if;
 if count_pages is null or count_pages not between 1 and 100 or array_ndims(page_text)<>1
    or array_lower(page_text,1)<>1 or array_position(page_text,null) is not null
    or (select sum(char_length(line)) from unnest(page_text) line)>2000000
    or (select max(char_length(line)) from unnest(page_text) line)>100000
 then raise invalid_parameter_value; end if;
 select exists(select from unnest(page_text) line where btrim(line,U&'\0009\000A\000B\000C\000D\0020\0085\00A0\1680\2000\2001\2002\2003\2004\2005\2006\2007\2008\2009\200A\2028\2029\202F\205F\3000')<>'')
 into searchable;
 if searchable then
   insert into evidence.pages(org,version_id,page_number,body)
     select t,v,position,line from unnest(page_text) with ordinality p(line,position);
   insert into evidence.chunks(org,version_id,item_id,page_number,chunk_index,start_offset,end_offset,body)
     select t,v,v,p.page_number,row_number() over(order by p.page_number,off)-1,off,
       least(off+2000,char_length(p.body)),substr(p.body,off+1,2000)
     from evidence.pages p cross join lateral generate_series(0,char_length(p.body)-1,2000) off
     where p.org=t and p.version_id=v and not p.blank;
 end if;
 update evidence.version_state set processing='needs_review',scan='clean',revision=revision+1,
   page_count=count_pages,extraction=case when searchable then 'succeeded' else 'no_text' end,
   review=case when searchable then 'pending' else 'blocked' end,
   code=case when not searchable then 'NO_TEXT' end,changed_at=clock_timestamp()
   where org=t and id=v;
 insert into evidence.history(org,service,action,version_id,revision,correlation)
 values(t,'processor',case when searchable then 'published' else 'no_text' end,v,expected+1,corr);
 return case when searchable then 'published' else 'no_text' end;
end $$;

create function evidence.visible(t uuid,doc uuid)
returns boolean language sql stable security definer set search_path=pg_catalog,pg_temp as $$
 select exists(select from evidence.documents d where d.org=t and d.id=doc and d.current_version is not null
   and trust.access(t) is not null and
   (d.sensitivity='confidential' or trust.access(t) in ('owner','security_admin','reviewer')))
$$;

create function evidence.readable(t uuid,v uuid)
returns boolean language sql stable security definer set search_path=pg_catalog,pg_temp as $$
 select exists(select from evidence.versions x join evidence.version_state s using(org,id)
   join evidence.documents d on d.org=t and d.id=x.document_id and d.current_version=v
   join trust.discover() a on a.org=t
   where x.org=t and x.id=v and evidence.visible(t,d.id) and
     (a.role in ('owner','security_admin','reviewer') or (a.role='contributor' and x.uploader=a.member))
     and s.retention='retained' and s.superseded_by is null and s.scan='clean'
     and s.extraction='succeeded' and s.review in ('approved','pending')
     and x.effective_on<=(statement_timestamp() at time zone 'UTC')::date
     and (x.review_due is null or x.review_due>(statement_timestamp() at time zone 'UTC')::date)
     and (x.expires_on is null or x.expires_on>(statement_timestamp() at time zone 'UTC')::date))
$$;

create function evidence.decide(t uuid,v uuid,expected bigint,decision_id uuid,
 result text,why text,corr uuid)
returns uuid language plpgsql security definer set search_path=pg_catalog,pg_temp as $$
declare
 actor uuid:=trust.evidence_actor(t);
 s evidence.version_state;
 old_decision evidence.decisions;
begin
 if trust.access(t) not in ('owner','security_admin','reviewer') then raise insufficient_privilege; end if;
 perform pg_advisory_xact_lock(hashtextextended(decision_id::text,5));
 select * into old_decision from evidence.decisions where org=t and id=decision_id;
 if found then
   if (old_decision.reviewer,old_decision.item_id,old_decision.expected_revision,old_decision.outcome,old_decision.reason)
       is distinct from (actor,v,expected,result,why) then raise invalid_parameter_value; end if;
   return decision_id;
 end if;
 s:=evidence.lock_current(t,v,expected);
 if s.review<>'pending' or not evidence.readable(t,v) or
    exists(select from evidence.versions where org=t and id=v and uploader=actor)
 then raise insufficient_privilege; end if;
 insert into evidence.decisions(id,org,item_id,version_id,reviewer,outcome,reason,expected_revision)
 values(decision_id,t,v,v,actor,result,why,expected);
 update evidence.version_state set processing=result,review=result,revision=revision+1,changed_at=clock_timestamp()
 where org=t and id=v;
 insert into evidence.history(org,actor,action,version_id,revision,correlation)
 values(t,actor,result,v,expected+1,corr);
 return decision_id;
end $$;
create function evidence.metadata(t uuid,v uuid)
returns boolean language sql stable security definer set search_path=pg_catalog,pg_temp as $$
 select exists(select from evidence.versions x join evidence.version_state s using(org,id)
   where x.org=t and x.id=v and s.retention='retained' and evidence.visible(t,x.document_id))
$$;
grant execute on function evidence.visible,evidence.metadata,evidence.readable,evidence.decide to trust_api;
reset role;
set local role trust_migration;
revoke create on schema evidence from trust_evidence;
-- Keep these guards independent from the higher-level routines. A later
-- migration adding a writer must not silently relax the transition graph.
create function evidence.guard_state() returns trigger
language plpgsql set search_path=pg_catalog,pg_temp as $$
begin
 if tg_op='INSERT' then
   if new.revision<>1 or new.attempt<>0 or new.processing<>'pending' or new.code is not null
      or new.scan<>'pending' or new.extraction<>'pending' or new.superseded_by is not null
      or new.retention<>'retained' or new.held then raise check_violation; end if;
   return new;
 end if;
 if new.revision<>old.revision+1 or new.id<>old.id or new.org<>old.org
    or old.superseded_by is not null or old.retention<>'retained'
    or new.retention<>old.retention or new.held<>old.held then raise check_violation; end if;
 if new.superseded_by is not null then
   if (new.processing,new.scan,new.extraction,new.review,new.attempt,new.page_count,new.code)
      is distinct from (old.processing,old.scan,old.extraction,old.review,old.attempt,old.page_count,old.code)
      or not exists(select from evidence.versions x where x.org=new.org and x.id=new.superseded_by
                    and x.predecessor=old.id)
   then raise check_violation; end if;
 elsif old.processing='pending' and new.processing='processing' then
   if new.attempt<>old.attempt+1 then raise check_violation; end if;
 elsif old.processing='processing' and new.processing in ('pending','failed','quarantined','needs_review') then
   if new.attempt<>old.attempt then raise check_violation; end if;
   if new.processing='needs_review' then
     if (select count(*) from evidence.observations o join evidence.versions v
           on v.org=o.org and v.id=o.version_id
         where o.org=new.org and o.version_id=new.id and o.digest=v.digest and o.size_bytes=v.size_bytes
           and ((o.stage='confirm' and o.verdict='verified') or
               (o.attempt=new.attempt and ((o.stage='scan' and o.verdict='clean')
                                          or (o.stage='parse' and o.verdict='parsed')))))<>3
     then raise check_violation; end if;
     if new.extraction='no_text' then
       if exists(select from evidence.pages where org=new.org and version_id=new.id)
       then raise check_violation; end if;
     else
       if (select count(*)<>new.page_count or max(page_number)<>new.page_count
                 or sum(char_length(body))>2000000 or bool_and(blank)
           from evidence.pages where org=new.org and version_id=new.id)
       then raise check_violation; end if;
       -- Compare every expected locator with the ordered, actual publication.
       if exists(
         with expected as (
           select page_number,off,row_number() over(order by page_number,off)-1 as idx,
                  substr(body,off+1,2000) as part
           from evidence.pages cross join lateral generate_series(0,char_length(body)-1,2000) off
           where org=new.org and version_id=new.id and not blank
         ), actual as (
           select page_number,start_offset,chunk_index,body from evidence.chunks
           where org=new.org and version_id=new.id
         )
         select from expected e full join actual a on a.chunk_index=e.idx
         where (a.page_number,a.start_offset,a.body) is distinct from (e.page_number,e.off,e.part)
       ) then raise check_violation; end if;
     end if;
   end if;
 elsif old.review='pending' and new.processing in ('approved','rejected') then
   if (new.attempt,new.page_count,new.code) is distinct from (old.attempt,old.page_count,old.code)
      or not exists(select from evidence.decisions where org=new.org and version_id=new.id
         and expected_revision=old.revision and outcome=new.review)
   then raise check_violation; end if;
 else raise check_violation;
 end if;
 return new;
end $$;
create trigger valid_transition before insert or update on evidence.version_state
 for each row execute function evidence.guard_state();

create function evidence.guard_pointer() returns trigger
language plpgsql set search_path=pg_catalog,pg_temp as $$
begin
 -- Let the composite FK report a foreign or missing document/version pair.
 if new.current_version is not null and not exists(
   select from evidence.versions v where v.org=new.org and v.document_id=new.id and v.id=new.current_version)
 then return new; end if;
 if not exists(select from evidence.versions v where v.org=new.org and v.document_id=new.id
     and v.id=new.current_version and v.predecessor is not distinct from old.current_version
     and (old.current_version is null or exists(select from evidence.version_state s
        where s.org=v.org and s.id=old.current_version and s.superseded_by=v.id)))
 then raise check_violation; end if;
 return new;
end $$;
create trigger forward_only before update of current_version on evidence.documents
 for each row execute function evidence.guard_pointer();

create function evidence.guard_session() returns trigger
language plpgsql set search_path=pg_catalog,pg_temp as $$
begin
 if old.state<>'reserved' or new.state='reserved' or
    (new.state='confirmed' and not exists(
       select from evidence.versions v join evidence.documents d on d.org=v.org and d.id=v.document_id
       where v.org=new.org and v.id=new.candidate and v.session_id=new.id and d.current_version=v.id
         and v.predecessor is not distinct from new.predecessor
         and (v.filename,v.effective_on,v.review_due,v.expires_on)
             is not distinct from (new.filename,new.effective_on,new.review_due,new.expires_on)))
 then raise check_violation; end if;
 return new;
end $$;
create trigger terminal_sessions before update of state,confirmed_version on evidence.upload_sessions
 for each row execute function evidence.guard_session();
create policy doc_read on evidence.documents for select to trust_api using(evidence.visible(org,id));
create policy version_read on evidence.versions for select to trust_api using(evidence.metadata(org,id));
create policy item_read on evidence.items for select to trust_api using(evidence.metadata(org,id));
create policy status_read on evidence.version_state for select to trust_api using(evidence.metadata(org,id));
create policy decision_read on evidence.decisions for select to trust_api using(evidence.metadata(org,item_id));
create policy pages_read on evidence.pages for select to trust_api using(
 (org,version_id) in (select x.org,x.id from evidence.versions x where evidence.readable(x.org,x.id)));
create policy chunks_read on evidence.chunks for select to trust_api using(
 (org,version_id) in (select x.org,x.id from evidence.versions x where evidence.readable(x.org,x.id)));
create policy history_read on evidence.history for select to trust_api using(trust.access(org) in ('owner','security_admin'));
grant select on evidence.documents,evidence.items,evidence.version_state,evidence.pages,evidence.chunks,evidence.history to trust_api;
grant select(org,id,document_id,number,predecessor,effective_on,review_due,expires_on,confirmed_at,uploader)
 on evidence.versions to trust_api;
grant select(org,id,item_id,version_id,outcome,decided_at,reviewer) on evidence.decisions to trust_api;
reset role;
