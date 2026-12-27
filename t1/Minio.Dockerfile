FROM golang:1.24.8-bookworm@sha256:4ed690d6649d63c312b99a6120025ec79ce3b542968a37da53d6236c7c61a848 AS builder
ENV GOTOOLCHAIN=local CGO_ENABLED=0 GOMAXPROCS=2 GOMEMLIMIT=1700MiB
WORKDIR /src
RUN git init . && git remote add origin https://github.com/minio/minio.git && \
    git fetch --depth=1 origin refs/tags/RELEASE.2025-10-15T17-29-55Z && \
    git checkout --detach FETCH_HEAD && \
    test "$(git rev-parse HEAD)" = 9e49d5e7a648f00e26f2246f4dc28e6b07f8c84a && \
    go build -mod=readonly -trimpath -ldflags="$(go run buildscripts/gen-ldflags.go)" -o /minio . && \
    /minio --version

FROM scratch
COPY --from=builder /minio /minio
USER 10001:10001
ENTRYPOINT ["/minio"]
