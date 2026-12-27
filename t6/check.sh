set -eu
python setup_lab.py init
initdb -D /tmp/db --encoding=UTF8 --auth-host=scram-sha-256 --auth-local=trust --pwfile=/run/secrets/pg_password >/dev/null
pg_ctl -D /tmp/db -l /tmp/log start
createdb -h /var/run/postgresql synthetic
alembic upgrade head
alembic downgrade 004_delivery
python setup_lab.py
python -u test_intake.py
pg_ctl -D /tmp/db stop
rm /run/secrets/pg_password /run/secrets/api_password /run/secrets/intake_password /run/secrets/key /run/secrets/cert /run/secrets/intake_access /run/secrets/intake_secret
