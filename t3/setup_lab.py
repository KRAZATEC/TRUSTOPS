"""Provision disposable synthetic credentials and the least-privilege API login."""
import datetime as dt
import os
from pathlib import Path
import secrets
import subprocess
import sys

from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa
import psycopg
from psycopg import sql

root = Path("/run/secrets")
client = Path(os.getenv("CLIENT_DIR",str(root)))


def initialize():
    for path in (root/"pg_password",client/"api_password",client/"intake_password"):
        if not path.exists():
            path.write_text(secrets.token_hex(32))
    if not (client/"cert").exists():
        key = rsa.generate_private_key(public_exponent=65537,key_size=2048)
        name = x509.Name([x509.NameAttribute(x509.NameOID.COMMON_NAME,"localhost")])
        now = dt.datetime.now(dt.timezone.utc)
        cert = (x509.CertificateBuilder().subject_name(name).issuer_name(name)
                .public_key(key.public_key()).serial_number(x509.random_serial_number())
                .not_valid_before(now-dt.timedelta(minutes=1)).not_valid_after(now+dt.timedelta(days=30))
                .add_extension(x509.SubjectAlternativeName([x509.DNSName("localhost")]),critical=False)
                .sign(key,hashes.SHA256()))
        (client/"key").write_bytes(key.private_bytes(serialization.Encoding.PEM,
                 serialization.PrivateFormat.PKCS8,serialization.NoEncryption()))
        (client/"cert").write_bytes(cert.public_bytes(serialization.Encoding.PEM))
    if os.getuid()==0:
        for path in ("key","cert","api_password","intake_password"):
            os.chown(client/path,10001,10001)
            (client/path).chmod(0o400)


def migrate():
    subprocess.run(["alembic","upgrade","head"],check=True)
    with psycopg.connect(host=os.getenv("PGHOST","postgres"), dbname="synthetic",user="postgres",
                         password=(root/"pg_password").read_text().strip()) as db:
        if not db.execute("select 1 from pg_roles where rolname='workspace_login'").fetchone():
            db.execute(sql.SQL("create role workspace_login login password {} in role trust_api")
                       .format(sql.Literal((client/"api_password").read_text().strip())))
        if not db.execute("select 1 from pg_roles where rolname='intake_login'").fetchone():
            db.execute(sql.SQL("create role intake_login login password {} in role trust_intake")
                       .format(sql.Literal((client/"intake_password").read_text().strip())))


if __name__=="__main__":
    initialize() if sys.argv[1:]==["init"] else migrate()
