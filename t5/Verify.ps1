$root = Split-Path -Parent $PSScriptRoot
docker build --progress=plain --target delivery-check --no-cache-filter delivery-check --output=type=cacheonly -f "$root/t3/Dockerfile" $root
if ($LASTEXITCODE) { throw "T5 verification failed" }
