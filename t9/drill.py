"""Offline synthetic teardown and disaster recovery. BuildKit tmpfs only."""
from hashlib import sha256
from base64 import b64encode
import os
from pathlib import Path
import subprocess
import psycopg
from psycopg import sql
from uuid import UUID
import json
import boto3
import httpx
from urllib.parse import urlsplit, urlunsplit
from botocore.config import Config
from botocore.exceptions import ClientError


def scoped_reader(ctx):
    """Distinguish private signer scope from the exact client capability."""
    root=ctx["root"]
    endpoint=os.environ["INTAKE_ENDPOINT"]
    config=dict(endpoint_url=endpoint,verify=str(root/"cert"),region_name="us-east-1")
    sts=boto3.client("sts",**config,aws_access_key_id=(root/"intake_access").read_text(),
        aws_secret_access_key=(root/"intake_secret").read_text())
    entries=ctx["admin"].execute("""select bucket,object_key::text,generation,digest
        from evidence.versions order by confirmed_at limit 2""").fetchall()
    bucket,key,version,digest=entries[0]
    # Force "latest" and the confirmed generation to have different content.
    body=b"synthetic later generation"
    upload=dict(Key=key,Body=body,ContentLength=len(body),
                ChecksumSHA256=b64encode(sha256(body).digest()).decode("ascii"))
    replacement=ctx["provider"].put_object(Bucket=bucket,**upload)
    assert replacement["VersionId"] != version
    statement=dict(Effect="Allow",Action=["s3:GetObjectVersion"],Resource=["arn:aws:s3:::"+bucket+"/"+key])
    creds=sts.assume_role(RoleArn="arn:aws:iam::123456789012:role/synthetic-reader",
        RoleSessionName="release-probe",DurationSeconds=900,
        Policy=json.dumps(dict(Version="2012-10-17",Statement=[statement])))["Credentials"]
    client=boto3.client("s3",**config,aws_access_key_id=creds["AccessKeyId"],
        aws_secret_access_key=creds["SecretAccessKey"],aws_session_token=creds["SessionToken"],
        config=Config(signature_version="s3v4",s3={"addressing_style":"path"}))
    response=client.get_object(Bucket=bucket,Key=key,VersionId=version)
    assert response["VersionId"]==version and sha256(response["Body"].read()).digest()==digest
    try:
        latest=client.get_object(Bucket=bucket,Key=key)
    except ClientError as exc:
        assert exc.response["ResponseMetadata"]["HTTPStatusCode"]==403
        latest_allowed=False
    else:
        latest["Body"].close()
        latest_allowed=True
        print("T9 BLOCKED MinIO STS permits latest for the allowed key")
    if not latest_allowed:
        for action,extra in [(client.head_object,{}),(client.get_object,{"VersionId":"null"}),
                             (client.get_object,{"VersionId":"invalid"})]:
            try:
                action(Bucket=bucket,Key=key,**extra)
            except ClientError as exc:
                assert exc.response["ResponseMetadata"]["HTTPStatusCode"]==403
            else:
                raise AssertionError("Missing or invalid generation permitted")
        print("T9 pinned older bytes, unversioned GET/HEAD and invalid generation denials PASS")
    # External callers receive only a signed URL. Never return STS credentials.
    url=client.generate_presigned_url("get_object",Params=dict(Bucket=bucket,Key=key,VersionId=version),ExpiresIn=60)
    parts=urlsplit(url)
    stripped=urlunsplit(parts._replace(query="&".join(p for p in parts.query.split("&") if not p.startswith("versionId="))))
    assert stripped!=url
    with httpx.Client(verify=config["verify"],trust_env=False) as reader:
        exact=reader.get(url)
        assert exact.status_code==200 and exact.headers["x-amz-version-id"]==version and sha256(exact.content).digest()==digest
        assert reader.get(stripped).status_code==403
        assert reader.get(url.replace(version,replacement["VersionId"])).status_code==403
        assert reader.get(url.replace(version,entries[1][2])).status_code in (403,404)
        if os.getenv("T9_RESTRICTED")=="1":
            # A normal signed read succeeds. The lab rejects replication metadata.
            assert reader.get(url,headers={"X-Minio-Replication-Request":"true"}).status_code==403
            assert reader.get(url+"&versionId="+version).status_code==403
            print("T9 replication metadata and duplicate generation denied PASS")
    for action,params in [
        (client.get_object,dict(Key=entries[1][1],VersionId=entries[1][2])),
        (client.list_objects_v2,{}),
        (client.put_object,upload),
        (client.delete_object,dict(Key=key,VersionId=version))]:
        try:
            action(Bucket=bucket,**params)
        except ClientError as exc:
            assert exc.response["ResponseMetadata"]["HTTPStatusCode"]==403
        else:
            raise AssertionError("Unexpected reader authority "+action.__name__+" "+",".join(params))
    print("T9 signed GET generation binding and STS foreign key, list, write and delete denials PASS")
    return not latest_allowed


def audit(db):
    tables=db.execute("""select nspname,relname,relrowsecurity,relforcerowsecurity
        from pg_class join pg_namespace n on n.oid=relnamespace
        where relkind='r' and nspname in ('trust','evidence','delivery','review','intake')
        and exists(select from pg_attribute where attrelid=pg_class.oid and attname='org')
        order by 1,2""").fetchall()
    assert len(tables)>=18 and all(r and f for _,_,r,f in tables)
    funcs=db.execute("""select nspname,proname,pg_get_userbyid(proowner),proconfig,
      array(select coalesce(pg_get_userbyid(grantee),'PUBLIC') from
        aclexplode(coalesce(proacl,acldefault('f',proowner))) where privilege_type='EXECUTE' order by grantee)
      from pg_proc join pg_namespace on pg_namespace.oid=pronamespace
      where prosecdef and nspname in ('trust','evidence','delivery','review','intake')
      order by 1,2""").fetchall()
    assert funcs
    for schema,name,owner,config,allowed in funcs:
        print("T9 routine",schema,name,owner,config,allowed)
        expected={"trust":"trust_entry","delivery":"trust_delivery",
                  "evidence":"trust_evidence","intake":"trust_evidence","review":"trust_evidence"}
        if name=="delivery_audit":
            expected["review"]="trust_delivery"
        assert owner==expected[schema] and config==["search_path=pg_catalog, pg_temp"]
        grants={
            "trust_api": "trust.access trust.active_identity trust.discover trust.identify trust.invite_receipt trust.mutate trust.roster trust.workspaces evidence.decide evidence.metadata evidence.readable evidence.visible review.audit review.delivery_audit review.summary",
            "trust_evidence": "trust.access trust.discover trust.evidence_actor",
            "trust_delivery": "trust.access evidence.fail evidence.publish evidence.start_processing",
            "trust_dispatch": "delivery.accept delivery.dispatch delivery.dispatch_error delivery.status",
            "trust_ops": "delivery.retry delivery.diagnostics",
            "trust_worker_backend": "delivery.claim delivery.claim_bound delivery.finish",
            "trust_reaper": "delivery.sweep",
            "trust_intake": "intake.binding intake.confirm intake.download intake.reserve",
        }
        intended={owner}|{role for role,methods in grants.items() if schema+"."+name in methods.split()}
        assert set(allowed)==intended,(schema,name,allowed)
    assert len(funcs)==37
    print("T9 forced RLS tables",len(tables),"privileged routines",len(funcs),"PASS")
    return [(s,n) for s,n,_,_ in tables if s!="trust"]


def role_checks(db,tables,A,B):
    roles=("trust_dispatch","trust_worker_backend","trust_ops","trust_reaper","trust_intake","trust_api","trust_lifecycle")
    for role in roles:
        for scope in (None,"","invalid",str(A),str(B)):
            with db.transaction(force_rollback=True):
                db.execute(sql.SQL("set local role {}").format(sql.Identifier(role)))
                if scope is not None:
                    db.execute("select set_config('trust.org',%s,true)",(scope,))
                for schema,name in tables:
                    ident=sql.Identifier(schema,name)
                    for template in ("select org from {} limit 1","delete from {}",
                                     "update {} set org=org","insert into {} default values","truncate {}"):
                        try:
                            with db.transaction(force_rollback=True):
                                result=db.execute(sql.SQL(template).format(ident))
                                assert template.startswith("select") and not result.fetchall(),(role,name,template)
                        except psycopg.errors.InsufficientPrivilege:
                            pass
    print("T9 D1 runtime role isolation without actor PASS",len(roles),len(tables))


def reconcile(db,store,ledger,tables):
    # Only the two disposable databases in this private cluster are valid.
    assert db.info.dbname in ("synthetic","recovery")
    org=UUID(ledger.read_text())
    with db.transaction():
        db.execute("set local role t9_lifecycle")
        db.execute("select set_config('trust.org',%s,true)",(str(org),))
        for s,n in sorted(tables):
            db.execute(sql.SQL("lock table {} in access exclusive mode").format(sql.Identifier(s,n)))
        if db.execute("select exists(select from evidence.version_state where org=%s and held)",(org,)).fetchone()[0]:
            raise RuntimeError("Hold blocks teardown")
        rows=db.execute("""select u.bucket,u.object_key::text,v.generation,u.size_bytes,u.digest
             from evidence.upload_sessions u left join evidence.versions v
             on v.org=u.org and v.session_id=u.id where u.org=%s""",(org,)).fetchall()
        for bucket,key,pinned,size,digest in rows:
            found=versions(store,bucket,key)
            if found:
                assert len(found)==1 and (not pinned or found[0]==pinned)
                erase(store,bucket,key,found[0],size,digest)
        # Immediate cyclic FKs validate at the end of this single statement.
        parts=[sql.SQL("removed{} as (delete from {} where org=%s)").format(sql.SQL(str(i)),sql.Identifier(s,n))
               for i,(s,n) in enumerate(tables)]
        db.execute(sql.SQL("with ")+sql.SQL(",").join(parts)+sql.SQL(" select 1"),[org]*len(parts))
    for s,n in tables:
        assert not db.execute(sql.SQL("select 1 from {} where org=%s").format(sql.Identifier(s,n)),(org,)).fetchone()
    return len(rows)


def versions(store,bucket,key):
    assert bucket=="synthetic-intake" and str(UUID(key))==key
    reply=store.list_object_versions(Bucket=bucket,Prefix=key)
    assert not reply["IsTruncated"] and not reply.get("DeleteMarkers")
    return [v["VersionId"] for v in reply.get("Versions",[]) if v["Key"]==key]


def erase(store,bucket,key,generation,size,digest):
    assert generation and generation.lower()!="null"
    params=dict(Bucket=bucket,Key=key,VersionId=generation)
    source=store.get_object(**params)
    assert source["VersionId"]==generation and source["ContentLength"]==size
    assert sha256(source["Body"].read()).digest()==digest
    store.delete_object(**params)
    assert generation not in versions(store,bucket,key)


def sweep(db,store,org,protected):
    count=0
    with db.transaction():
        rows=db.execute("""select id,bucket,object_key::text,size_bytes,digest from evidence.upload_sessions u
          where org=%s and state in ('reserved','expired') and deadline<=clock_timestamp()
          and not exists(select from evidence.versions v where v.session_id=u.id or v.object_key=u.object_key)
          for update skip locked""",(org,)).fetchall()
        for sid,bucket,key,size,digest in rows:
            if str(sid) in protected:
                continue
            db.execute("update evidence.upload_sessions set state='expired' where id=%s and state='reserved'",(sid,))
            generations=versions(store,bucket,key)
            if len(generations)==1:
                erase(store,bucket,key,generations[0],size,digest)
                count+=1
    return count


def rehearse(ctx):
    assert os.getenv("T9_DRILL")=="1" and os.environ["INTAKE_ENDPOINT"]=="https://localhost:9000"
    db,store,A,B=[ctx[k] for k in ("admin","provider","A","B")]
    assert db.info.host=="127.0.0.1" and db.info.dbname=="synthetic"
    tables=audit(db)
    assert len(tables)==18
    role_checks(db,tables,A,B)
    # Scoped offline role only in this disposable lab. No runtime memberships.
    db.execute("create role t9_lifecycle nologin")
    db.execute("grant usage on schema evidence,delivery,intake,review to t9_lifecycle")
    for s,n in tables:
        ident=sql.Identifier(s,n)
        db.execute(sql.SQL("grant select,delete on {} to t9_lifecycle").format(ident))
        db.execute(sql.SQL("create policy t9_scope on {} to t9_lifecycle using(org::text=current_setting('trust.org',true))").format(ident))
    orphan=ctx["reserve"]("Bowner",B)
    ctx["put"](orphan)
    sid=orphan["session_id"]
    assert sweep(db,store,B,set())==0
    db.execute("""update evidence.upload_sessions set reserved_at=reserved_at-interval '16 minutes',
        deadline=deadline-interval '16 minutes' where id=%s""",(sid,))
    assert sweep(db,store,B,{sid})==0
    with psycopg.connect(db.info.dsn,password=(ctx["root"]/"pg_password").read_text()) as locker:
        locker.execute("select id from evidence.upload_sessions where id=%s for update",(sid,))
        assert sweep(db,store,B,set())==0
    assert sweep(db,store,B,set())==1 and sweep(db,store,B,set())==0
    print("T9 STOR-06 pending, held, in-flight lock, expired orphan and repeated sweep PASS")
    def run(*args):
        subprocess.run([args[0],"-h","/var/run/postgresql",*args[1:]],check=True)
    backup="/tmp/clean.dump"
    run("pg_dump","-Fc","-f",backup,"synthetic")
    ledger=Path("/tmp/purge-ledger")
    with ledger.open("x") as f:
        ledger.chmod(0o600)
        f.write(str(A))
        f.flush()
        os.fsync(f.fileno())
    db.execute("revoke connect on database synthetic from public")
    count=reconcile(db,store,ledger,tables)
    assert count and not reconcile(db,store,ledger,tables)
    run("createdb","recovery")
    db.execute("revoke connect on database recovery from public")
    run("pg_restore","--exit-on-error","--single-transaction","-d","recovery",backup)
    with psycopg.connect(host="/var/run/postgresql",dbname="recovery",autocommit=True) as restored:
        assert not restored.execute("select has_database_privilege('workspace_login','recovery','CONNECT')").fetchone()[0]
        assert restored.execute("select count(*) from evidence.chunks where org=%s",(A,)).fetchone()[0]>0
        assert reconcile(restored,store,ledger,tables)==count
        assert not reconcile(restored,store,ledger,tables)
        kept=restored.execute("select bucket,object_key::text,generation,digest from evidence.versions where org=%s",(B,)).fetchall()
        assert len(kept)==db.execute("select count(*) from evidence.versions where org=%s",(B,)).fetchone()[0]>0
        for bucket,key,generation,digest in kept:
            data=store.get_object(Bucket=bucket,Key=key,VersionId=generation)
            assert data["VersionId"]==generation and sha256(data["Body"].read()).digest()==digest
        assert len(store.list_object_versions(Bucket=bucket)["Versions"])==len(kept)
        assert audit(restored)==tables
    run("dropdb","recovery")
    Path(backup).unlink()
    ledger.unlink()
    print("T9 offline dump, restricted restore and ledger replay PASS sessions",count,"preserved",len(kept))
