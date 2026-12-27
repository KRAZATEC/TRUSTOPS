import os
from alembic import context
from sqlalchemy import create_engine
from sqlalchemy.engine import URL

url = URL.create("postgresql+psycopg", username="postgres", host=os.getenv("PGHOST", "postgres"),
                 database="synthetic", password=open("/run/secrets/pg_password").read().strip())
with create_engine(url).connect() as connection:
    context.configure(connection=connection)
    with context.begin_transaction():
        context.run_migrations()
