FROM golang:1.24.8-bookworm@sha256:4ed690d6649d63c312b99a6120025ec79ce3b542968a37da53d6236c7c61a848 AS builder
ENV GOTOOLCHAIN=local CGO_ENABLED=0 GOMAXPROCS=2 GOMEMLIMIT=1700MiB
WORKDIR /src
RUN git init . && git remote add origin https://github.com/minio/minio.git && \
    git fetch --depth=1 origin refs/tags/RELEASE.2025-10-15T17-29-55Z && \
    git checkout --detach FETCH_HEAD && \
    test "$(git rev-parse HEAD)" = 9e49d5e7a648f00e26f2246f4dc28e6b07f8c84a && \
    go build -mod=readonly -trimpath -ldflags="$(go run buildscripts/gen-ldflags.go)" -o /minio . && \
    /minio --version

FROM golang:1.27.4-bookworm@sha256:ce59b41415e2524ae99926fe1f37ce48ba8c194dcbd2a56a65436cdcefa2bd34 AS patched
ENV GOTOOLCHAIN=local CGO_ENABLED=0 GOMAXPROCS=2 GOMEMLIMIT=1350MiB
WORKDIR /src
COPY --from=builder /src/ ./
RUN --mount=type=cache,target=/go/pkg/mod,from=builder,source=/go/pkg/mod,id=minio-review go get github.com/apache/thrift@v0.24.0 github.com/buger/jsonparser@v1.1.2 github.com/go-jose/go-jose/v4@v4.1.6 github.com/klauspost/compress@v1.20.2 github.com/rabbitmq/amqp091-go@v1.13.0 golang.org/x/net@v0.64.0 google.golang.org/grpc@v1.83.2 && go mod tidy && go mod verify
RUN <<'PATCH'
set -eu
f=cmd/object-handlers.go
test "$(grep -Ec '^func .* (HeadObjectHandler|GetObjectHandler|GetObjectAttributesHandler)\(' "$f")" = 3
sed -i -E '/^func .* (HeadObjectHandler|GetObjectHandler|GetObjectAttributesHandler)\(/a\ if !trustopsVersion(r) { w.WriteHeader(http.StatusForbidden); return }' "$f"
cat >cmd/trustops-version.go <<'GO'
package cmd

import (
    "net/http"
    "net/url"
    "regexp"
)

// This private synthetic store only uses MinIO-generated version UUIDs.
var trustopsID = regexp.MustCompile("^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$")

func trustopsVersion(r *http.Request) bool {
    query, err := url.ParseQuery(r.URL.RawQuery)
    versions := query["versionId"]
    return err == nil && len(versions) == 1 && trustopsID.MatchString(versions[0])
}
GO
gofmt -w cmd/trustops-version.go "$f"
PATCH
RUN --mount=type=cache,target=/go/pkg/mod,from=builder,source=/go/pkg/mod,id=minio-review --mount=type=cache,target=/root/.cache/go-build,id=review-build go build -mod=readonly -trimpath -ldflags="$(go run buildscripts/gen-ldflags.go)" -o /minio . && /minio --version && sha256sum /minio go.mod go.sum
FROM scratch
COPY --from=patched /minio /minio
USER 10001:10001
ENTRYPOINT ["/minio"]

