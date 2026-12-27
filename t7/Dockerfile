FROM python:3.13-slim-bookworm@sha256:e7eb637a371cde6969075753238611dfda78dc9eeea4b5790708ebf4f1addee7 AS base
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /work
FROM base AS wheels
COPY *.lock ./
RUN for version in 7.0.1 7.4.2; do pip install --no-cache-dir --no-deps --only-binary=:all: --require-hashes -r "$version.lock" -t "/opt/$version" || exit 1; done
FROM wheels AS compare
COPY *.py ./
RUN mkdir /results && chown 10001 /results
USER 10001
RUN --network=none --mount=type=tmpfs,target=/tmp python compare.py
FROM scratch AS reports
COPY --from=compare /results/ /
