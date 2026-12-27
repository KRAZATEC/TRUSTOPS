FROM golang:1.24.8-bookworm@sha256:4ed690d6649d63c312b99a6120025ec79ce3b542968a37da53d6236c7c61a848 AS builder
ENV GOTOOLCHAIN=local CGO_ENABLED=0 GOMAXPROCS=2 GOMEMLIMIT=1700MiB
WORKDIR /src
RUN git init . && git remote add origin https://github.com/minio/minio.git && \
    git fetch --depth=1 origin refs/tags/RELEASE.2025-10-15T17-29-55Z && \
    git checkout --detach FETCH_HEAD && \
    test "$(git rev-parse HEAD)" = 9e49d5e7a648f00e26f2246f4dc28e6b07f8c84a && \
    go build -mod=readonly -trimpath -ldflags="$(go run buildscripts/gen-ldflags.go)" -o /minio . && \
    /minio --version

FROM golang:1.27.5-bookworm@sha256:d545147393d9f53226bb60624f0f53a6173493c9d3eb456ec800e15b9152036e AS patched
ENV GOTOOLCHAIN=local CGO_ENABLED=0 GOMAXPROCS=2 GOMEMLIMIT=1350MiB
WORKDIR /src
COPY --from=builder /src/ ./
RUN --mount=type=cache,target=/go/pkg/mod,from=builder,source=/go/pkg/mod,id=minio-review go get github.com/apache/thrift@v0.24.0 github.com/buger/jsonparser@v1.1.2 github.com/go-jose/go-jose/v4@v4.1.6 github.com/klauspost/compress@v1.20.2 github.com/rabbitmq/amqp091-go@v1.14.0 filippo.io/edwards25519@v1.1.1 github.com/Azure/go-ntlmssp@v0.1.1 github.com/eclipse/paho.mqtt.golang@v1.5.1 github.com/prometheus/prometheus@v0.311.3 go.mongodb.org/mongo-driver@v1.17.7 go.opentelemetry.io/otel/sdk@v1.47.0 golang.org/x/net@v0.64.0 google.golang.org/grpc@v1.83.2 && go list -mod=mod -deps . >/dev/null && go mod verify
RUN --mount=type=cache,target=/go/pkg/mod,from=builder,source=/go/pkg/mod,id=minio-review go get github.com/go-openapi/swag/yamlutils@v0.27.1 && go list -mod=mod -deps . >/dev/null && go mod verify
RUN <<'PATCH'
set -eu
f=cmd/object-handlers.go
test "$(grep -c '^func .* AssumeRoleWith' cmd/sts-handlers.go)" = 6
test "$(grep -c '^func .* SelectObjectContentHandler(' "$f")" = 1
sed -i '/^func .* AssumeRoleWith/a\ w.WriteHeader(http.StatusForbidden); return' cmd/sts-handlers.go
sed -i '/^func .* SelectObjectContentHandler(/a\ w.WriteHeader(http.StatusForbidden); return' "$f"
sed -i 's/^func setRequestValidityMiddleware(/func upstreamRequestValidityMiddleware(/' cmd/generic-handlers.go
test "$(grep -Ec '^func .* (HeadObjectHandler|GetObjectHandler|GetObjectAttributesHandler)\(' "$f")" = 3
sed -i -E '/^func .* (HeadObjectHandler|GetObjectHandler|GetObjectAttributesHandler)\(/a\ if !trustopsVersion(r) { w.WriteHeader(http.StatusForbidden); return }' "$f"
cat >cmd/trustops-version.go <<'GO'
package cmd

import (
    "net/http"
    "net/url"
    "regexp"
    "strings"
)

// Synthetic intake is single-request only. No replication or streaming trailers.
func setRequestValidityMiddleware(next http.Handler) http.Handler {
    upstream := upstreamRequestValidityMiddleware(next)
    return http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
        if len(r.TransferEncoding) != 0 || len(r.Trailer) != 0 ||
            !trustopsHeaders(r.Header) || !trustopsHeaders(r.URL.Query()) {
            w.WriteHeader(http.StatusForbidden)
            return
        }
        upstream.ServeHTTP(w, r)
    })
}

func trustopsHeaders(fields map[string][]string) bool {
    for key, values := range fields {
        name := strings.ToLower(key)
        if strings.HasPrefix(name, "x-minio-") || strings.HasPrefix(name, "x-amz-replication-") ||
            name == "x-amz-trailer" || name == "trailer" { return false }
        if name == "x-amz-content-sha256" || name == "content-encoding" {
            for _, value := range values {
                value = strings.ToLower(value)
                if strings.Contains(value, "streaming-") || strings.Contains(value, "aws-chunked") { return false }
            }
        }
    }
    return true
}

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
RUN --mount=type=cache,target=/go/pkg/mod,from=builder,source=/go/pkg/mod,id=minio-review --mount=type=cache,target=/root/.cache/go-build,id=review-build GOMAXPROCS=1 GOMEMLIMIT=1150MiB go build -p 1 -v -mod=readonly -trimpath -ldflags="$(go run buildscripts/gen-ldflags.go)" -o /minio . && /minio --version && sha256sum /minio go.mod go.sum
FROM scratch
COPY --from=patched /minio /minio
USER 10001:10001
ENTRYPOINT ["/minio"]





