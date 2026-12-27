FROM python:3.13-slim-bookworm@sha256:e7eb637a371cde6969075753238611dfda78dc9eeea4b5790708ebf4f1addee7 AS runner
RUN pip install --no-cache-dir alembic==1.16.5 "psycopg[binary]==3.2.10" SQLAlchemy==2.0.43
FROM pgvector/pgvector:0.8.7-pg18@sha256:38681dc6eaf55308e2a4c6de392d131652dcfac70e1263e35cd9b5ea3fe39782 AS verify
COPY --from=runner /usr/local/ /usr/local/
ENV LD_LIBRARY_PATH=/usr/local/lib PGHOST=127.0.0.1
WORKDIR /work
COPY migrations migrations
COPY alembic.ini verify.py ./
RUN mkdir -p /run/secrets && chown postgres /run/secrets
USER postgres
RUN --network=none --mount=type=tmpfs,target=/tmp <<'CHECK'
set -eu
python -c "import secrets;print(secrets.token_hex(32))" > /tmp/key
ln -s /tmp/key /run/secrets/pg_password
initdb -D /tmp/db --auth-host=scram-sha-256 --auth-local=trust --pwfile=/tmp/key >/dev/null
pg_ctl -D /tmp/db -l /tmp/log start
createdb -h /var/run/postgresql synthetic
alembic upgrade head
alembic downgrade base
alembic upgrade head
python -u verify.py
pg_ctl -D /tmp/db stop
rm /run/secrets/pg_password
CHECK
