ARG LAB_MINIO=trustops-t6-minio:latest
ARG LAB_CLAMAV=clamav/clamav:1.5.5_base@sha256:ee425afd8686954aa1cb6588d92d38ede7b26323e8a1c16b4a9fa1d05032463a
FROM ${LAB_MINIO} AS lab-minio
FROM node:22-bookworm-slim@sha256:c88745c2d38bc82ba20d2bdfdb18423b1d2b8968dbcfc6dbae140044ed14b31e AS webdeps
WORKDIR /web
ENV npm_config_fetch_retries=1 npm_config_fetch_timeout=25000 npm_config_loglevel=http
RUN npm install --no-audit --no-fund react@19.1.1 react-dom@19.1.1 lucide-react@0.468.0 typescript@5.8.3 @types/react@19.1.10 @types/react-dom@19.1.9 tailwindcss@3.4.17 esbuild@0.25.10
FROM webdeps AS browser
RUN npm install --no-audit --no-fund playwright-core@1.55.0 @sparticuz/chromium@140.0.0
FROM python:3.13-slim-bookworm@sha256:e7eb637a371cde6969075753238611dfda78dc9eeea4b5790708ebf4f1addee7 AS python
RUN pip install --no-cache-dir alembic==1.16.5 "psycopg[binary]==3.2.10" SQLAlchemy==2.0.43 fastapi==0.168.5 starlette==1.11.2 uvicorn==0.35.0 httpx==0.28.1 "PyJWT[crypto]==2.15.1" email-validator==2.2.0 urllib3==2.8.1 && pip check
FROM python AS intake-python
RUN pip install --no-cache-dir boto3==1.40.70 botocore==1.40.76 && pip check
FROM pgvector/pgvector:0.8.7-pg18@sha256:38681dc6eaf55308e2a4c6de392d131652dcfac70e1263e35cd9b5ea3fe39782 AS testdeps
RUN apt-get update && apt-get install -y --no-install-recommends libnss3 libatk-bridge2.0-0 libdrm2 libxkbcommon0 libgbm1 libasound2 libcups2 libxcomposite1 libxdamage1 libxrandr2 libpango-1.0-0 libcairo2 fonts-liberation libatomic1 && rm -rf /var/lib/apt/lists/*
COPY --from=intake-python /usr/local/ /usr/local/
COPY --from=browser /usr/local/bin/node /usr/local/bin/node
COPY --from=browser /web/node_modules /work/node_modules
FROM webdeps AS web
COPY t3/app.tsx t3/style.css t3/index.html t6/Evidence.tsx t8/Review.tsx ./
RUN ./node_modules/.bin/tsc --noEmit --strict --skipLibCheck --esModuleInterop --target es2022 --moduleResolution node --jsx react-jsx app.tsx && \
    ./node_modules/.bin/esbuild app.tsx --bundle --minify --outfile=dist/app.js && \
    ./node_modules/.bin/tailwindcss -i style.css -o dist/app.css --content '*.tsx' --minify && cp index.html dist/
FROM python:3.13-alpine@sha256:2dafa4c95926379dcc636436837cce19e084c7c42cf65f141e011529febca06e AS deployed
RUN apk add --no-cache busybox=1.38.0-r13 busybox-binsh=1.38.0-r13 ssl_client=1.38.0-r13 sqlite-libs=3.54.1-r1
COPY t9/constraints.txt /constraints.txt
ENV PIP_CONSTRAINT=/constraints.txt PIP_ONLY_BINARY=:all: PIP_NO_CACHE_DIR=1
RUN pip install httpx "PyJWT[crypto]" && pip check
FROM deployed AS service-deps
RUN pip install fastapi uvicorn "psycopg[binary]" email-validator && pip check
FROM service-deps AS api-image
RUN pip install boto3 && pip check && pip uninstall -y pip
FROM api-image AS runtime
WORKDIR /work
COPY t3/api.py t3/auth.py ./
COPY t6/intake.py t6/storage.py t8/review.py ./
COPY --from=web /web/dist dist
USER 10001
RUN --network=none python -B -c "import api,auth,psycopg,storage,review; assert psycopg.pq.version()>0"
CMD ["uvicorn","api:app","--host","0.0.0.0","--port","8443","--no-access-log","--ssl-keyfile","/run/secrets/key","--ssl-certfile","/run/secrets/cert"]
FROM python AS migrate
WORKDIR /work
COPY t2/alembic.ini t3/setup_lab.py ./
COPY t2/migrations migrations
COPY t3/002_workspace.py migrations/versions/
COPY t4/003_evidence.py t4/003_evidence.sql migrations/versions/
COPY t5/004_delivery.py t5/004_delivery.sql migrations/versions/
COPY t6/005_intake.py t6/005_intake.sql migrations/versions/
COPY t7/006_extraction.py t7/006_extraction.sql migrations/versions/
COPY t8/007_review.py t8/007_review.sql migrations/versions/
COPY t5/provision.py t5/delivery.py ./
CMD ["python","setup_lab.py"]
FROM pgvector/pgvector:0.8.7-pg18@sha256:38681dc6eaf55308e2a4c6de392d131652dcfac70e1263e35cd9b5ea3fe39782 AS intake-base
COPY --from=intake-python /usr/local/ /usr/local/
COPY --from=webdeps /usr/local/bin/node /usr/local/bin/node
ENV LD_LIBRARY_PATH=/usr/local/lib PGHOST=127.0.0.1 HOME=/tmp
WORKDIR /work
COPY --from=migrate /work/ ./
COPY t3/api.py t3/auth.py t5/wf16.py t6/*.py t6/*.cjs t6/WF-01.json t6/check.sh ./
COPY t8/review.py ./
RUN mkdir /run/secrets dist && chown postgres /run/secrets
USER postgres
FROM intake-base AS intake-check
ARG T6_REALTIME=0
RUN --network=none --mount=type=tmpfs,target=/tmp sh check.sh
FROM intake-base AS transport-check
COPY t9/transport.py ./
RUN --network=none python -u transport.py
FROM intake-base AS storage-check
COPY --from=lab-minio /minio /minio
COPY t9/drill.py ./
ARG T9_RESTRICTED=0
ENV MINIO_LIVE=1 T9_STORAGE=1
RUN --network=none --mount=type=tmpfs,target=/tmp --mount=type=bind,from=python,source=/tmp,target=/scratch,rw \
    mkdir /scratch/db /scratch/storage && ln -s /scratch/db /tmp/db && sh check.sh
FROM testdeps AS browser-base
COPY --from=intake-base /work/ /work/
COPY --from=web /web/dist /work/dist
WORKDIR /work
ENV LD_LIBRARY_PATH=/usr/local/lib PGHOST=127.0.0.1 HOME=/tmp T6_BROWSER=1 ORIGIN=https://localhost:8443
RUN mkdir /run/secrets && chown postgres /run/secrets
USER postgres
FROM browser-base AS browser-intake
ARG T6_REALTIME=1
RUN --network=none --mount=type=tmpfs,target=/tmp sh check.sh
FROM browser-base AS provider-check
COPY --from=lab-minio /minio /minio
ENV MINIO_LIVE=1 T6_REALTIME=1
RUN --network=none --mount=type=tmpfs,target=/tmp sh check.sh
FROM api-image AS extraction-api
WORKDIR /work
COPY t5/delivery.py t7/extraction_api.py ./
USER 10001
RUN --network=none python -B -c "import extraction_api"
CMD ["uvicorn","extraction_api:app","--host","0.0.0.0","--port","9443","--no-access-log","--no-proxy-headers","--ssl-keyfile","/run/delivery/key","--ssl-certfile","/run/delivery/cert"]
FROM service-deps AS service-image
RUN pip uninstall -y pip
FROM service-image AS delivery-runtime
WORKDIR /work
COPY t5/delivery.py t5/ops.py t5/wf16.py ./
USER 10001
RUN --network=none python -B -c "import delivery,wf16"
CMD ["uvicorn","delivery:app","--host","0.0.0.0","--port","9443","--no-access-log","--no-proxy-headers","--ssl-keyfile","/run/delivery/key","--ssl-certfile","/run/delivery/cert"]
FROM service-image AS workflow-runtime
WORKDIR /work
COPY t6/wf01.py ./
COPY t7/observer.py t7/runner.py ./
USER 10001
RUN --network=none python -B -c "import wf01,observer"
CMD ["uvicorn","wf01:app","--host","0.0.0.0","--port","9444","--no-access-log","--no-proxy-headers","--ssl-keyfile","/run/workflow/key","--ssl-certfile","/run/workflow/cert"]
FROM pgvector/pgvector:0.8.7-pg18@sha256:38681dc6eaf55308e2a4c6de392d131652dcfac70e1263e35cd9b5ea3fe39782 AS delivery-check
COPY --from=python /usr/local/ /usr/local/
ENV LD_LIBRARY_PATH=/usr/local/lib PGHOST=127.0.0.1
WORKDIR /work
COPY --from=migrate /work/ ./
COPY t5/*.py ./
COPY t5/WF-16.json t5/check_alert.cjs ./
COPY --from=webdeps /usr/local/bin/node /usr/local/bin/node
RUN mkdir /run/secrets && chown postgres /run/secrets
USER postgres
ARG T5_REALTIME=0
RUN --network=none --mount=type=tmpfs,target=/tmp <<'CHECK'
set -eu
node check_alert.cjs
python setup_lab.py init
initdb -D /tmp/db --encoding=UTF8 --auth-host=scram-sha-256 --auth-local=trust --pwfile=/run/secrets/pg_password >/dev/null
pg_ctl -D /tmp/db -l /tmp/log start
createdb -h /var/run/postgresql synthetic
alembic upgrade head
alembic downgrade 003_evidence
python setup_lab.py
python -u test_delivery.py
pg_ctl -D /tmp/db stop
rm /run/secrets/pg_password /run/secrets/api_password /run/secrets/key /run/secrets/cert /run/secrets/intake_password
CHECK
FROM python AS candidates
COPY t7/*.lock ./
RUN for version in 7.0.1 7.4.2; do pip install --no-cache-dir --no-deps --only-binary=:all: --require-hashes -r "$version.lock" -t "/opt/$version" || exit 1; done
FROM browser-base AS review-check
COPY --from=candidates /opt/7.4.2 /opt/7.4.2
COPY --from=trustops-t6-minio:latest /minio /minio
COPY t7/fixtures.py t7/runner.py t7/parse_pdf.py t7/supervisor.py t8/test_review.py t8/browser-review.cjs ./
ENV MINIO_LIVE=1 T8_CHECK=1
RUN --network=none --mount=type=tmpfs,target=/tmp sh check.sh
FROM deployed AS extraction-worker
RUN pip uninstall -y pip
WORKDIR /work
COPY --from=candidates /opt/7.4.2 /opt/7.4.2
COPY t7/worker.py t7/scanner.py t7/parse_pdf.py t7/runner.py t7/supervisor.py ./
USER 10001
RUN --network=none --mount=type=bind,source=t7/fixtures.py,target=/work/fixtures.py <<'CHECK'
python -B - <<'PY'
import worker, fixtures, runner
with runner.sealed(fixtures.pdf()) as source:
    assert runner.parse(source,worker.VERSION)["pages"][0]["text"]=="PAGE_ONE"
PY
CHECK
CMD ["python","-B","worker.py"]
FROM extraction-worker AS worker-corpus
COPY --from=candidates /opt/7.0.1 /opt/7.0.1
COPY t7/*.lock t7/fixtures.py t7/compare.py ./
USER root
RUN mkdir /results && chown 10001 /results
USER 10001
RUN --network=none --mount=type=tmpfs,target=/tmp python -B compare.py
FROM scratch AS worker-reports
COPY --from=worker-corpus /results/ /
FROM ${LAB_CLAMAV} AS fresh
RUN freshclam --stdout
FROM browser-base AS release-check
COPY --from=candidates /opt/7.4.2 /opt/7.4.2
COPY --from=lab-minio /minio /minio
COPY t7/fixtures.py t7/runner.py t7/parse_pdf.py t7/supervisor.py t8/test_review.py t8/browser-review.cjs t9/drill.py ./
ENV MINIO_LIVE=1 T8_CHECK=1 T9_DRILL=1
RUN --network=none --mount=type=tmpfs,target=/tmp sh check.sh
FROM intake-base AS extraction-fixture
COPY --from=extraction-worker /opt/7.4.2 /opt/7.4.2
COPY --from=lab-minio /minio /minio
COPY --from=fresh /etc/clamav/certs /etc/clamav/certs
COPY t7/*.py t7/*.cjs t7/WF-02.json ./
ENV MINIO_LIVE=1
FROM extraction-fixture AS capacity-check
COPY t9/capacity.py ./
ENV T9_CAPACITY=1
# The writable mount is disposable and never committed. Keep secrets in tmpfs.
RUN --network=none --mount=type=tmpfs,target=/tmp --mount=from=fresh,target=/clam --mount=type=bind,from=python,source=/tmp,target=/scratch,rw \
    mkdir /scratch/db /scratch/storage && ln -s /scratch/db /tmp/db && sh check.sh
FROM extraction-fixture AS extraction-check
ENV T7_CHECK=1
RUN --network=none --mount=type=tmpfs,target=/tmp --mount=from=fresh,target=/clam sh check.sh
FROM pgvector/pgvector:0.8.7-pg18@sha256:38681dc6eaf55308e2a4c6de392d131652dcfac70e1263e35cd9b5ea3fe39782 AS evidence-base
COPY --from=python /usr/local/ /usr/local/
ENV LD_LIBRARY_PATH=/usr/local/lib PGHOST=127.0.0.1
WORKDIR /work
COPY --from=migrate /work/ ./
COPY t4/verify.py ./
RUN mkdir /run/secrets && chown postgres /run/secrets
USER postgres
FROM evidence-base AS questionnaire-formats
COPY --from=candidates /opt/7.4.2 /opt/7.4.2
COPY t7/parse_pdf.py t7/runner.py t7/fixtures.py m2/*.py ./
RUN --network=none --mount=type=tmpfs,target=/tmp python -B formats_check.py
FROM evidence-base AS questionnaire-check
COPY m2/008_questionnaire.* migrations/versions/
COPY m2/check.py ./
RUN --network=none --mount=type=tmpfs,target=/tmp <<'CHECK'
set -eu
python setup_lab.py init
initdb -D /tmp/db --encoding=UTF8 --auth-host=scram-sha-256 --auth-local=trust --pwfile=/run/secrets/pg_password >/dev/null
pg_ctl -D /tmp/db -l /tmp/log start
createdb -h /var/run/postgresql synthetic
alembic upgrade 007_review
alembic upgrade head
alembic downgrade 007_review
alembic upgrade head
python -u check.py
pg_ctl -D /tmp/db stop
rm /run/secrets/pg_password /run/secrets/api_password /run/secrets/key /run/secrets/cert /run/secrets/intake_password
CHECK
FROM evidence-base AS identity-check
COPY t2/verify.py identity_checks.py
ENV T9_FINAL=1
RUN --network=none --mount=type=tmpfs,target=/tmp <<'CHECK'
set -eu
python setup_lab.py init
initdb -D /tmp/db --encoding=UTF8 --auth-host=scram-sha-256 --auth-local=trust --pwfile=/run/secrets/pg_password >/dev/null
pg_ctl -D /tmp/db -l /tmp/log start
createdb -h /var/run/postgresql synthetic
alembic upgrade head
alembic downgrade base
alembic upgrade head
python -u identity_checks.py
pg_ctl -D /tmp/db stop
rm /run/secrets/pg_password /run/secrets/api_password /run/secrets/intake_password /run/secrets/key /run/secrets/cert
CHECK
FROM evidence-base AS lifecycle-check
COPY --from=candidates /opt/ /opt/
COPY t7/lifecycle.py t7/parse_pdf.py t7/runner.py t7/fixtures.py ./
RUN --network=none --mount=type=tmpfs,target=/tmp <<'CHECK'
set -eu
python setup_lab.py init
initdb -D /tmp/db --encoding=UTF8 --auth-host=scram-sha-256 --auth-local=trust --pwfile=/run/secrets/pg_password >/dev/null
pg_ctl -D /tmp/db -l /tmp/log start
createdb -h /var/run/postgresql synthetic
alembic upgrade head
alembic downgrade 002_workspace
python setup_lab.py
python -u lifecycle.py
pg_ctl -D /tmp/db stop
rm /run/secrets/pg_password /run/secrets/api_password /run/secrets/key /run/secrets/cert /run/secrets/intake_password
CHECK
FROM evidence-base AS evidence-check
RUN --network=none --mount=type=tmpfs,target=/tmp <<'CHECK'
set -eu
python setup_lab.py init
initdb -D /tmp/db --encoding=UTF8 --auth-host=scram-sha-256 --auth-local=trust --pwfile=/run/secrets/pg_password >/dev/null
pg_ctl -D /tmp/db -l /tmp/log start
createdb -h /var/run/postgresql synthetic
alembic upgrade head
alembic downgrade 002_workspace
python setup_lab.py
python -u verify.py
pg_ctl -D /tmp/db stop
rm /run/secrets/pg_password /run/secrets/api_password /run/secrets/key /run/secrets/cert /run/secrets/intake_password
CHECK
FROM pgvector/pgvector:0.8.7-pg18@sha256:38681dc6eaf55308e2a4c6de392d131652dcfac70e1263e35cd9b5ea3fe39782 AS api-check
COPY --from=intake-python /usr/local/ /usr/local/
ENV LD_LIBRARY_PATH=/usr/local/lib PGHOST=127.0.0.1 API_ONLY=1
WORKDIR /work
COPY --from=migrate /work/ ./
COPY t3/api.py t3/auth.py t3/verify.py t6/intake.py t6/storage.py t8/review.py ./
RUN mkdir /run/secrets dist && chown postgres /run/secrets
USER postgres
RUN --network=none --mount=type=tmpfs,target=/tmp <<'CHECK'
set -eu
python setup_lab.py init
initdb -D /tmp/db --auth-host=scram-sha-256 --auth-local=trust --pwfile=/run/secrets/pg_password >/dev/null
pg_ctl -D /tmp/db -l /tmp/log start
createdb -h /var/run/postgresql synthetic
alembic upgrade head
alembic downgrade 001_identity
python setup_lab.py
python -u verify.py
pg_ctl -D /tmp/db stop
rm /run/secrets/pg_password /run/secrets/api_password /run/secrets/key /run/secrets/cert /run/secrets/intake_password
CHECK
FROM quay.io/keycloak/keycloak:26.8.4@sha256:d6fa62cdbf02f731d58ecc23d26dc90d3696a7bd839d6452189ad19b454bb165 AS identity
FROM axllent/mailpit:v1.35.1@sha256:1f1a10999bb1ff72519f4d2693b1e08d878dd90f3beeb6abb5ecf1889f960721 AS mail
FROM eclipse-temurin:21-jre-jammy@sha256:c49679030e6d840bd2ec87f6f0fe4bef44f788db4b80128c2b09f71563aa1a7f AS java
FROM testdeps AS live
ENV LD_LIBRARY_PATH=/usr/local/lib PGHOST=127.0.0.1 JAVA_HOME=/opt/java/openjdk BACKCHANNEL=http://127.0.0.1:8180/realms/synthetic SMTP_HOST=127.0.0.1
COPY --from=java /opt/java/openjdk /opt/java/openjdk
COPY --from=mail /mailpit /usr/local/bin/mailpit
COPY --from=identity --chown=postgres /opt/keycloak /opt/keycloak
WORKDIR /work
COPY --from=migrate /work/ ./
COPY --from=runtime /work/ ./
RUN mkdir /run/secrets && chown postgres /run/secrets
USER postgres
ENV JAVA_OPTS_KC_HEAP="-Xms64m -Xmx400m" HOME=/tmp
COPY t3/synthetic-realm.json t3/live.cjs ./
RUN --network=none --mount=type=tmpfs,target=/tmp <<'CHECK'
set -eu
python setup_lab.py init
initdb -D /tmp/db --auth-host=scram-sha-256 --auth-local=trust --pwfile=/run/secrets/pg_password >/dev/null
pg_ctl -D /tmp/db -l /tmp/log start
createdb -h /var/run/postgresql synthetic
python setup_lab.py
mailpit >/tmp/mail.log 2>&1 &
uvicorn api:app --host 127.0.0.1 --port 8443 --no-access-log --ssl-keyfile /run/secrets/key --ssl-certfile /run/secrets/cert &
mkdir -p /opt/keycloak/data/import
python - <<'PY'
import json,secrets
realm=json.load(open("synthetic-realm.json"))
realm["smtpServer"]["host"]="127.0.0.1"
pwd=secrets.token_urlsafe(24)
open("/tmp/password","w").write(pwd)
realm["users"]=[dict(username=name+"@example.com",email=name+"@example.com",emailVerified=True,firstName=name,lastName="Lab",enabled=True,requiredActions=["CONFIGURE_TOTP"],credentials=[dict(type="password",value=pwd,temporary=False)]) for name in ("owner","guest")]
json.dump(realm,open("/opt/keycloak/data/import/synthetic-realm.json","w"))
PY
/opt/keycloak/bin/kc.sh start-dev --import-realm --hostname=http://localhost:8180 --http-port=8180 >/tmp/identity.log 2>&1 &
pid=$!
python - <<'PY'
import time,httpx
for _ in range(150):
    try:
        if httpx.get("http://127.0.0.1:8180/realms/synthetic/.well-known/openid-configuration").status_code==200:
            break
    except httpx.HTTPError:
        pass
    time.sleep(1)
else:
    print(open("/tmp/identity.log").read()[-1200:])
    raise SystemExit(1)
PY
node live.cjs
kill $pid
wait $pid || true
pg_ctl -D /tmp/db stop
rm -rf /opt/keycloak/data
rm /run/secrets/pg_password /run/secrets/api_password /run/secrets/key /run/secrets/cert /run/secrets/intake_password
CHECK
FROM aquasec/trivy:0.69.3@sha256:bcc376de8d77cfe086a917230e818dc9f8528e3c852f7b1aff648949b6258d1c AS scanner-tool
ENV TRIVY_DISABLE_TELEMETRY=true TRIVY_SKIP_VERSION_CHECK=true
FROM scanner-tool AS advisory-db
RUN trivy image --download-db-only
FROM advisory-db AS scan-runtime
RUN --network=none --mount=from=runtime,target=/target trivy rootfs --offline-scan --skip-db-update --scanners vuln --format json --output /runtime.json /target
RUN --network=none --mount=from=extraction-worker,target=/target trivy rootfs --offline-scan --skip-db-update --scanners vuln --format json --output /worker.json /target
RUN --network=none --mount=from=webdeps,target=/target trivy fs --offline-scan --skip-db-update --scanners vuln --format json --output /web.json /target/web
RUN --network=none --mount=from=extraction-api,target=/target trivy rootfs --offline-scan --skip-db-update --scanners vuln --format json --output /extraction.json /target
RUN --network=none --mount=from=delivery-runtime,target=/target trivy rootfs --offline-scan --skip-db-update --scanners vuln --format json --output /delivery.json /target
RUN --network=none --mount=from=workflow-runtime,target=/target trivy rootfs --offline-scan --skip-db-update --scanners vuln --format json --output /workflow.json /target
FROM scratch AS reports-t9
COPY --from=scan-runtime /runtime.json /worker.json /web.json /extraction.json /delivery.json /workflow.json /
FROM docker.n8n.io/n8nio/n8n:3.7.6@sha256:159f0a34add1ebc16dfc788997f2c2d7efafc505527ce735564245520df7d7b4 AS n8n3
FROM docker.n8n.io/n8nio/n8n:2.50.20@sha256:3c9a1d50887db9e6b4ba90cc68528c92ec0bf13527be0ad9ef3220434e456899 AS n8n2
FROM advisory-db AS scan-services
ENV TRIVY_OFFLINE_SCAN=true TRIVY_SKIP_DB_UPDATE=true TRIVY_SKIP_JAVA_DB_UPDATE=true TRIVY_SCANNERS=vuln TRIVY_FORMAT=json TRIVY_PARALLEL=1
RUN --network=none --mount=from=trustops-t6-minio:latest,target=/target trivy rootfs -o /storage.json /target
RUN --network=none --mount=from=mail,target=/target trivy rootfs -o /mail.json /target
RUN --network=none --mount=from=intake-base,target=/target trivy rootfs --pkg-types os -o /postgres.json /target
RUN --network=none --mount=from=fresh,target=/target trivy rootfs -o /clamav.json /target
RUN --network=none --mount=from=n8n3,target=/target trivy rootfs --list-all-pkgs=false -o /n8n3.json /target
RUN --network=none --mount=from=n8n2,target=/target trivy rootfs --list-all-pkgs=false -o /n8n2.json /target
RUN TRIVY_SKIP_JAVA_DB_UPDATE=false trivy image --download-java-db-only
RUN --network=none --mount=from=identity,target=/target trivy rootfs --list-all-pkgs=false -o /keycloak.json /target
FROM scratch AS service-reports
COPY --from=scan-services /storage.json /mail.json /postgres.json /clamav.json /n8n3.json /n8n2.json /keycloak.json /
FROM runtime AS policy-check
COPY t9/policy_check.py ./
RUN --network=none python -B policy_check.py
FROM browser-base AS questionnaire-browser
COPY --from=candidates /opt/7.4.2 /opt/7.4.2
COPY m2/008_questionnaire.* migrations/versions/
COPY m2/assurance.sql ./
COPY t7/parse_pdf.py t7/runner.py t7/fixtures.py m2/*.py m2/*.html m2/*.cjs ./
RUN --network=none --mount=type=tmpfs,target=/tmp <<'CHECK'
set -eu
python setup_lab.py init
initdb -D /tmp/db --encoding=UTF8 --auth-host=scram-sha-256 --auth-local=trust --pwfile=/run/secrets/pg_password >/dev/null
pg_ctl -D /tmp/db -l /tmp/log start
createdb -h /var/run/postgresql synthetic
alembic upgrade head
python -B -u lab.py
pg_ctl -D /tmp/db stop
rm /run/secrets/pg_password /run/secrets/api_password /run/secrets/key /run/secrets/cert /run/secrets/intake_password
CHECK
FROM testdeps AS verify
ENV LD_LIBRARY_PATH=/usr/local/lib PGHOST=127.0.0.1 ORIGIN=https://localhost:8443
WORKDIR /work
COPY --from=migrate /work/ ./
COPY --from=runtime /work/ ./
COPY t3/verify.py t3/browser.cjs ./
RUN mkdir /run/secrets && chown postgres /run/secrets
USER postgres
RUN --network=none --mount=type=tmpfs,target=/tmp <<'CHECK'
set -eu
export HOME=/tmp
python setup_lab.py init
initdb -D /tmp/db --auth-host=scram-sha-256 --auth-local=trust --pwfile=/run/secrets/pg_password >/dev/null
pg_ctl -D /tmp/db -l /tmp/log start
createdb -h /var/run/postgresql synthetic
alembic upgrade head
alembic downgrade 001_identity
python setup_lab.py
python -u verify.py
pg_ctl -D /tmp/db stop
rm /run/secrets/pg_password /run/secrets/api_password /run/secrets/key /run/secrets/cert /run/secrets/intake_password
CHECK
