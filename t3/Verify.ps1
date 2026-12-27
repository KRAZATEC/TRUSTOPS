$root = Split-Path -Parent $PSScriptRoot
docker compose -f "$PSScriptRoot/compose.yaml" config --quiet
if ($LASTEXITCODE) { throw 'Invalid T3 Compose configuration' }
foreach ($stage in 'verify', 'live') {
    docker build --progress=plain --target $stage --no-cache-filter $stage --output=type=cacheonly -f "$PSScriptRoot/Dockerfile" $root
    if ($LASTEXITCODE) { throw "T3 $stage verification failed" }
}
