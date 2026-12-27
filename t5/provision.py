"""Run as the lab migrator, never inside a service or worker."""
import os
from pathlib import Path
import secrets

import psycopg
from psycopg import sql

from delivery import ROLES


def provision(admin, directory):
    for name, role in ROLES.items():
        login = role + "_login"
        path = directory / name
        if admin.execute("select 1 from pg_roles where rolname=%s", (login,)).fetchone():
            if not path.exists():
                raise RuntimeError("Existing backend login has no corresponding secret")
            continue
        if not path.exists():
            with path.open("x") as stream:
                os.fchmod(stream.fileno(),0o400)
                stream.write(secrets.token_hex(32))
                if os.getuid()==0:
                    os.fchown(stream.fileno(),10001,10001)
        admin.execute(sql.SQL("create role {} login password {} in role {}").format(
            sql.Identifier(login),sql.Literal(path.read_text().strip()),sql.Identifier(role)))


if __name__=="__main__":
    with psycopg.connect(host=os.getenv("PGHOST","postgres"),dbname="synthetic",user="postgres",
            password=Path("/run/secrets/pg_password").read_text().strip()) as db:
        provision(db,Path(os.environ["DELIVERY_CONFIG"]))
