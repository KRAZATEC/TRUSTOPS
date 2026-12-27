param([switch]$Realtime,[switch]$RefreshSignatures,[switch]$Workflows)
$ErrorActionPreference='Stop'
Push-Location (Join-Path $PSScriptRoot '..')
try {
    docker build --progress=plain --target reports --no-cache-filter compare --output=type=local,dest=t7/results t7
    if ($LASTEXITCODE) { throw 'Candidate comparison failed' }
    docker build -f t1/Minio.Dockerfile -t trustops-t6-minio t1
    if ($LASTEXITCODE) { throw 'Pinned MinIO build failed' }
    foreach ($target in 'lifecycle-check','delivery-check','extraction-api','extraction-worker','workflow-runtime','extraction-check') {
        $options=@('--no-cache-filter',$target)
        if ($target -eq 'delivery-check' -and $Realtime) { $options+=@('--build-arg','T5_REALTIME=1') }
        if ($target -eq 'extraction-check' -and $RefreshSignatures) { $options=@('--no-cache-filter','fresh,extraction-check') }
        docker build --target $target @options --progress=plain --output=type=cacheonly -f t3/Dockerfile .
        if ($LASTEXITCODE) { throw "$target failed" }
    }
    docker compose --profile processing -f t7/compose.yaml config --quiet
    if ($LASTEXITCODE) { throw 'Invalid processing configuration' }
    docker build --target daemon --output=type=cacheonly -f t7/Scanner.Dockerfile t7
    if ($LASTEXITCODE) { throw 'Scanner build failed' }
    if ($Workflows) {
        foreach ($digest in '3c9a1d50887db9e6b4ba90cc68528c92ec0bf13527be0ad9ef3220434e456899','159f0a34add1ebc16dfc788997f2c2d7efafc505527ce735564245520df7d7b4') {
            docker build --no-cache --progress=plain --output=type=cacheonly --build-arg "CANDIDATE=docker.n8n.io/n8nio/n8n@sha256:$digest" -f t7/Workflow.Dockerfile .
            if ($LASTEXITCODE) { throw "Status workflow failed on $digest" }
        }
    }
} finally { Pop-Location }
