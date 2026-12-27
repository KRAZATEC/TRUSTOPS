$root = Split-Path -Parent $PSScriptRoot
docker build --progress=plain --target evidence-check --no-cache-filter evidence-check --output=type=cacheonly -f "$root/t3/Dockerfile" $root
if ($LASTEXITCODE) { throw "T4 verification failed" }
