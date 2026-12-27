FROM clamav/clamav:1.5.5_base@sha256:ee425afd8686954aa1cb6588d92d38ede7b26323e8a1c16b4a9fa1d05032463a AS fresh
RUN freshclam --stdout
FROM fresh AS daemon
RUN mkdir -p /run/scan && chown 10001:10001 /run/scan
COPY clamd.conf /etc/clamav/isolated.conf
USER 10001
ENTRYPOINT ["/usr/sbin/clamd","-c","/etc/clamav/isolated.conf"]
FROM python:3.13-slim-bookworm@sha256:e7eb637a371cde6969075753238611dfda78dc9eeea4b5790708ebf4f1addee7 AS base
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /work
COPY scanner.py runner.py scancheck.py fixtures.py ./
COPY --from=fresh /etc/clamav/certs /etc/clamav/certs
USER 10001
RUN --network=none --mount=type=tmpfs,target=/tmp --mount=from=fresh,target=/clam python scancheck.py
