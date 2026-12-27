param([switch]$Regression)
$ErrorActionPreference='Stop'
Push-Location (Join-Path $PSScriptRoot '..')
try {
    docker build -f t1/Minio.Dockerfile -t trustops-t6-minio t1
    if ($LASTEXITCODE) { throw 'Pinned MinIO build failed' }
    $targets=@('review-check')
    if ($Regression) { $targets+=@('verify','evidence-check','delivery-check','provider-check') }
    foreach ($target in $targets) {
        docker build --target $target --no-cache-filter $target --progress=plain --output=type=cacheonly -f t3/Dockerfile .
        if ($LASTEXITCODE) { throw "$target failed" }
    }
} finally { Pop-Location }
