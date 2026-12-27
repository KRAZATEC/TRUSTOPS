-- Disposable synthetic extension only. Bootstrap after 008.
create extension if not exists vector;
create table survey.policy(
 org uuid primary key references trust.organizations,
 formats text[] not null check('unknown'=any(formats)),
 labels jsonb not null,
 review_days integer not null check(review_days between 1 and 90)
);
create table survey.chunks(
 org uuid references trust.organizations, source text, version int check(version>0),
 control text not null, kind text not null, body text not null, page int not null check(page>0),
 state text not null, sensitivity text not null, effective timestamptz not null,
 expires timestamptz not null check(expires>effective), provenance jsonb not null,
 embedding vector(3), model text not null,
 primary key(org,source,version),
 check(state='approved' or embedding is null)
);
create table survey.activity(
 org uuid, seq bigint generated always as identity, form uuid not null, rev int not null,
 operation uuid not null, digest text not null, actor uuid not null, action text not null,
 details jsonb not null, at timestamptz not null default clock_timestamp(),
 primary key(org,seq), unique(org,operation),
 foreign key(org,form,rev) references survey.events,
 foreign key(org,actor) references trust.memberships(org,id)
);
create index on survey.activity(org,form,rev,seq);
do $$
declare r text;
begin
 foreach r in array array['chunks','activity','policy'] loop
  execute format('alter table survey.%I enable row level security',r);
  execute format('alter table survey.%I force row level security',r);
  execute format('create policy scoped on survey.%I to survey_lab using (trust.access(org) in (''owner'',''security_admin''))',r);
 end loop;
end$$;
grant select on survey.policy to survey_lab;
grant select,insert on survey.activity,survey.chunks to survey_lab;
