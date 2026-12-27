# Review candidates only. Keep the T1 and T9 reference artifacts unchanged.
FROM axllent/mailpit:v1.35.1@sha256:1f1a10999bb1ff72519f4d2693b1e08d878dd90f3beeb6abb5ecf1889f960721 AS mail
RUN apk add --no-cache busybox=1.38.0-r13 busybox-binsh=1.38.0-r13 ssl_client=1.38.0-r13
RUN --network=none <<'CHECK'
set -eu
/mailpit --disable-version-check &
pid=$!
trap 'kill "$pid"' EXIT
for i in 1 2 3 4 5; do
    if wget -qO- http://127.0.0.1:8025/readyz; then echo "Mailpit ready PASS"; exit 0; fi
    sleep 1
done
exit 1
CHECK

FROM clamav/clamav:1.5.5_base@sha256:ee425afd8686954aa1cb6588d92d38ede7b26323e8a1c16b4a9fa1d05032463a AS clamav
RUN apk add --no-cache busybox=1.38.0-r13 busybox-binsh=1.38.0-r13 ssl_client=1.38.0-r13 libcurl=8.24.0-r0
RUN --network=none clamd --version && freshclam --version

FROM postgres:18.7-alpine@sha256:8b91ad9fee480dd9c050dd82285299bd6922db2a7cf19afb00fdb936ec561ce5 AS pg
RUN apk add --no-cache busybox=1.38.0-r13 busybox-binsh=1.38.0-r13 ssl_client=1.38.0-r13
FROM pg AS vector
RUN apk add --no-cache build-base git && git clone --depth 1 -b v0.8.7 https://github.com/pgvector/pgvector.git /build && \
    cd /build && test "$(git rev-parse HEAD)" = f37c13f68b57d2c3472b2214fbcff699d6d34876 && \
    make OPTFLAGS="" with_llvm=no && make install with_llvm=no DESTDIR=/install
FROM pg AS postgres
COPY --from=vector /install/ /
RUN apk add --no-cache krb5-libs=1.22.5-r0
# Start directly as postgres. The entrypoint needs gosu only when invoked by root.
RUN --network=none rm /usr/local/bin/gosu
USER postgres
RUN --network=none --mount=type=tmpfs,target=/tmp <<'CHECK'
set -eu
export PGDATA=/tmp/db POSTGRES_PASSWORD_FILE=/tmp/test-password
head -c 32 /dev/urandom | base64 >"$POSTGRES_PASSWORD_FILE"
docker-entrypoint.sh postgres -c listen_addresses='' > /tmp/entry.log 2>&1 &
pid=$!
for i in $(seq 1 60); do
    kill -0 "$pid" || { tail -20 /tmp/entry.log; exit 1; }
    if grep -q 'init process complete' /tmp/entry.log && pg_isready -q -U postgres; then break; fi
    sleep 1
done
psql -U postgres -v ON_ERROR_STOP=1 -c "CREATE EXTENSION vector"
test "$(psql -U postgres -Atc "SHOW server_version_num")" = 180007
test "$(psql -U postgres -Atc "SELECT extversion FROM pg_extension WHERE extname='vector'")" = 0.8.7
test "$(psql -U postgres -Atc "SELECT '[1,2]'::vector <-> '[4,6]'::vector")" = 5
pg_ctl -D /tmp/db -w stop
wait "$pid"
echo "PostgreSQL 18.7 pgvector 0.8.7 PASS"
CHECK

FROM aquasec/trivy:0.69.3@sha256:bcc376de8d77cfe086a917230e818dc9f8528e3c852f7b1aff648949b6258d1c AS scanner
RUN trivy image --download-db-only
ENV TRIVY_OFFLINE_SCAN=true TRIVY_SKIP_DB_UPDATE=true TRIVY_SKIP_JAVA_DB_UPDATE=true TRIVY_SCANNERS=vuln TRIVY_FORMAT=json TRIVY_PARALLEL=1
FROM scanner AS scan-tools
RUN --network=none --mount=from=mail,target=/target trivy rootfs -o /mail.json /target
RUN --network=none --mount=from=clamav,target=/target trivy rootfs -o /clamav.json /target
FROM scratch AS tools-reports
COPY --from=scan-tools /mail.json /clamav.json /
FROM scanner AS scan-pg
RUN --network=none --mount=from=postgres,target=/target trivy rootfs -o /postgres.json /target
FROM scratch AS pg-reports
COPY --from=scan-pg /postgres.json /
FROM scanner AS scan-storage
RUN --network=none --mount=from=trustops-minio:review,target=/target trivy rootfs -o /storage.json /target
FROM scratch AS storage-reports
COPY --from=scan-storage /storage.json /



