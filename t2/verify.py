"""Synthetic database contract checks. Never run against a shared cluster."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from secrets import token_bytes
from threading import Barrier
from uuid import uuid4
import os
import psycopg
from psycopg import errors


def connect():
    return psycopg.connect(host=os.getenv("PGHOST", "postgres"), dbname="synthetic", user="postgres",
                           password=open("/run/secrets/pg_password").read().strip(), autocommit=True)


admin = connect()
print(admin.execute("show server_version").fetchone())
admin.execute("create extension vector")
print(admin.execute("select extversion from pg_extension where extname='vector'").fetchone())
pool = connect()
pool.execute("set session authorization trust_api")


@contextmanager
def request(user=None, org=None, conn=pool):
    with conn.transaction():
        if user:
            for field, value in dict(subject=user, issuer="synthetic", verified_email=user+"@test.invalid",
                                     display_name=user).items():
                conn.execute("select set_config(%s,%s,true)", ("trust."+field, value))
        if org is not None:
            conn.execute("select set_config('trust.org',%s,true)", (str(org),))
        yield conn.execute


@contextmanager
def denied(error=errors.InsufficientPrivilege):
    try:
        yield
    except error:
        return
    raise AssertionError(f"expected {error}")


def mutate(user, op, tenant=None, key=None, conn=pool, **fields):
    with request(user, tenant, conn) as query:
        args = dict(op=op, k=key or uuid4(), correlation_id=uuid4(), tenant=tenant, **fields)
        params = ",".join(name+"=>%s" for name in args)
        return query(f"select * from trust.mutate({params})", tuple(args.values())).fetchone()


def race(fn, users):
    gate = Barrier(2)

    def attempt(user):
        with connect() as c:
            c.execute("set session authorization trust_api")
            gate.wait(timeout=10)
            try:
                return fn(user, c)
            except errors.InsufficientPrivilege:
                return None

    with ThreadPoolExecutor(2) as executor:
        winners = list(filter(None, executor.map(attempt, users)))
        assert len(winners) == 1
        return winners[0]


roles = ["owner", "security_admin", "reviewer", "contributor", "viewer"]
members = {}
orgs = {}
for label in "BA":
    owner = label+"owner"
    for role in roles:
        user = "shared" if (label, role) in [("A", "contributor"), ("B", "viewer")] else label+role
        with request(user) as q:
            q("select trust.identify()")
        if role == "owner":
            key = uuid4()
            data = dict(org_name=label, org_slug=label.lower(), zone="UTC")
            t, mid, _ = mutate(owner, "create", key=key, **data)
            assert mutate(owner, "create", key=key, **data)[0] == t
            with denied(errors.InvalidParameterValue):
                mutate(owner, "create", key=key, **(data | {"org_name": "other"}))
            orgs[label] = t
        else:
            token = token_bytes(32)
            invite = dict(address=" "+user.upper()+"@TEST.INVALID ", new_role=role)
            old = token_bytes(32)
            mutate(owner, "invite", t, token_digest=old, **invite)
            mutate(owner, "invite", t, token_digest=token, **invite)
            with denied():
                mutate(user, "accept", token_digest=old)
            with denied():
                mutate(owner, "accept", token_digest=token)
            _, mid, _ = race(lambda u, c: mutate(u, "accept", conn=c, token_digest=token), [user]*2)
        members[label, user] = mid
A, B = orgs["A"], orgs["B"]
assert admin.execute("select count(*) from trust.memberships").fetchone() == (10,)
assert admin.execute("select count(*) from trust.users").fetchone() == (9,)
print("Bootstrap PASS, 2 organizations, 9 identities, 10 memberships, 8 single-winner invitation races")

tables = ["organizations", "memberships", "invitations", "audit", "bootstrap_keys", "request_keys"]
assert admin.execute("""select count(*) from pg_class where relnamespace='trust'::regnamespace
 and relname=any(%s) and relrowsecurity and relforcerowsecurity""", (tables,)).fetchone() == (6,)
for scope in [None, "", "bad", A, B]:
    for table in tables:
        for stmt in ["insert into trust.{} default values", "update trust.{} set id=id",
                     "delete from trust.{}", "truncate trust.{}"]:
            with denied(), request("Aowner", scope) as q:
                q(stmt.format(table))
        if table in ["bootstrap_keys", "request_keys", "invitations"]:
            with denied(), request("Aowner", scope) as q:
                q("select id from trust."+table)
        else:
            with request("Aowner", scope) as q:
                col = "id" if table == "organizations" else "org"
                assert q(f"select distinct {col} from trust.{table}").fetchall() == ([(A,)] if scope == A else [])
print("D1 PASS")
for label, t in orgs.items():
    for (tenant, user), mid in members.items():
        if tenant == label:
            with request(user, t) as q:
                privileged = user in [label+"owner", label+"security_admin"]
                assert len(q("select id from trust.memberships").fetchall()) == (5 if privileged else 0)
                assert bool(q("select id from trust.audit").fetchall()) == privileged
for i in range(100):
    for scope, role in [(A, "contributor"), (B, "viewer"), (None, None)]:
        try:
            with request("shared", scope) as q:
                assert q("select trust.access(%s)", (scope or A,)).fetchone() == (role,)
                assert not q("select id from trust.audit").fetchall()
                if i % 4 == 1:
                    raise RuntimeError
                if i % 4 == 2:
                    q("select 1/0")
                if i % 4 == 3:
                    q("set local statement_timeout='5ms'")
                    q("select pg_sleep(1)")
                    raise AssertionError
        except (RuntimeError, errors.DivisionByZero, errors.QueryCanceled):
            pass
        assert not pool.execute("select * from trust.discover()").fetchall()
        assert not pool.execute("select id from trust.organizations").fetchall()
print("D2 PASS, 100 cycles")
with denied(errors.ForeignKeyViolation):
    admin.execute("update trust.invitations set invited_by=%s where org=%s", (members["B","Bowner"], A))
with denied(errors.ForeignKeyViolation):
    admin.execute("update trust.audit set actor=%s where org=%s", (members["A","Aowner"], B))
with denied(errors.ForeignKeyViolation):
    admin.execute("update trust.bootstrap_keys set member=%s where org=%s", (members["B","Bowner"], A))
with denied(errors.ForeignKeyViolation):
    admin.execute("update trust.request_keys set org=%s where org=%s", (B,A))
print("D3 PASS, T2 references")
with denied(), request() as q:
    q("select * from trust.mutate('create',gen_random_uuid(),gen_random_uuid())")
with denied(errors.InvalidTransactionState), pool.transaction():
    pool.execute("set transaction isolation level repeatable read")
    mutate("Aowner","change",A,target_id=members["A","shared"],expected=1,new_role="owner")
expired = token_bytes(32)
mutate("Aowner","invite", A, address="late@test.invalid", new_role="viewer", token_digest=expired)
admin.execute("""update trust.invitations set created_at=created_at-interval '2 days',
                 expires_at=expires_at-interval '2 days' where token_hash=%s""", (expired,))
with request("late") as q:
    q("select trust.identify()")
with denied():
    mutate("late", "accept", token_digest=expired)
admin.execute("update trust.users set active=false where subject='late'")
with denied(), request("late") as q:
    q("select trust.identify()")
with denied(), request("Aowner", B) as q:
    q("select * from trust.mutate('change',gen_random_uuid(),gen_random_uuid(),%s,%s,1,'owner')",
      (A, members["A","shared"]))
with denied():
    mutate("Asecurity_admin", "change", A, target_id=members["A","Aowner"], expected=1, new_role="viewer")
with denied():
    mutate("Asecurity_admin", "change", A, target_id=members["A","shared"], expected=1, new_role="owner")
mutate("Aowner", "change", A, target_id=members["A","shared"], expected=1, new_state="suspended")
with request("shared", A) as q:
    assert not q("select * from trust.organizations").fetchall()
    assert q("select org from trust.discover()").fetchall() == [(B,)]
token = token_bytes(32)
mutate("Aowner", "invite", A, address="shared@test.invalid", token_digest=token, new_role="owner")
with denied():
    mutate("shared","accept",token_digest=token)
print("D4 PASS, T2 scope")
mutate("Aowner","change",A,target_id=members["A","Areviewer"],expected=1,new_role="owner")
race(lambda u,c: mutate(u,"change",A,conn=c,target_id=members["A",u],
                         expected=1 if u=="Aowner" else 2,new_state="removed"), ["Aowner","Areviewer"])
assert admin.execute("""select count(*) from trust.memberships where org=%s and state='active'
 and role='owner'""",(A,)).fetchone()==(1,)
for name in ["trust_entry","trust_migration","postgres"]:
    with denied():
        pool.execute("set role "+name)
print("D5 PASS")
funcs = admin.execute("""select proname,pg_get_userbyid(proowner),proconfig,prosecdef,
 has_function_privilege('trust_api',oid,'EXECUTE'),
 exists(select from aclexplode(proacl) where grantee=0)
 from pg_proc where pronamespace='trust'::regnamespace""").fetchall()
expected={"actor","identify","access","mutate","discover"}
if os.getenv("T9_FINAL")=="1":
    expected.update({"active_identity","workspaces","roster","invite_receipt","evidence_actor"})
assert {row[0] for row in funcs} == expected
for name, owner, config, protected, allowed, public in funcs:
    assert owner=="trust_entry" and protected and config==["search_path=pg_catalog, pg_temp"]
    assert not public and allowed==(name not in ("actor","evidence_actor"))
for role in ["trust_api","trust_dispatch","trust_worker_backend","trust_lifecycle","trust_entry","trust_migration"]:
    assert admin.execute("""select not (rolsuper or rolbypassrls or rolcreaterole or rolcreatedb or rolcanlogin)
      from pg_roles where rolname=%s""",(role,)).fetchone()==(True,)
    if role in ("trust_entry","trust_migration","trust_api"):
        continue
    with connect() as c:
        c.execute("set session authorization "+role)
        for call in ["trust.discover()", "trust.identify()", "trust.access(null)", "trust.mutate(null,null,null)", "trust.audit"]:
            with denied():
                c.execute("select * from "+call)
with denied():
    pool.execute("select trust.actor()")
with request("Bowner", B) as q:
    for name in tables+["users"]:
        q("create temp table "+name+" (trap int)")
    q("select trust.identify()")
    assert q("select org from trust.discover()").fetchall()==[(B,)]
    assert q("select trust.access(%s)",(B,)).fetchone()==("owner",)
    q("select * from trust.mutate('change',gen_random_uuid(),gen_random_uuid(),%s,%s,1,'viewer')",
      (B,members["B","Breviewer"]))
print("D6 PASS")
