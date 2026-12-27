param(
    [switch]$Provider,
    [switch]$Candidates,
    [switch]$Fast
)
$ErrorActionPreference = 'Stop'
Push-Location (Join-Path $PSScriptRoot '..')
try {
    $target = 'browser-intake'
    if ($Fast) { $target = 'intake-check' }
    if ($Provider) {
        docker build --progress=plain -f t1/Minio.Dockerfile -t trustops-t6-minio t1
        if ($LASTEXITCODE) { throw 'Pinned storage build failed' }
        $target = 'provider-check'
    }
    docker build --progress=plain --target $target --no-cache-filter $target --output=type=cacheonly -f t3/Dockerfile .
    if ($LASTEXITCODE) { throw 'Intake checks failed' }
    if ($Candidates) {
        $failures = @()
        $images = [ordered]@{
            '2.50.20' = '3c9a1d50887db9e6b4ba90cc68528c92ec0bf13527be0ad9ef3220434e456899'
            '3.7.6' = '159f0a34add1ebc16dfc788997f2c2d7efafc505527ce735564245520df7d7b4'
        }
        foreach ($entry in $images.GetEnumerator()) {
            Write-Host "Checking n8n $($entry.Key)"
            $image = "docker.n8n.io/n8nio/n8n@sha256:$($entry.Value)"
            docker build --progress=plain --no-cache --output=type=cacheonly --build-arg "CANDIDATE=$image" -f t6/Candidate.Dockerfile t6
            if ($LASTEXITCODE) { $failures += $entry.Key }
        }
        if ($failures.Count) { throw "Workflow checks failed for $failures" }
    }
}
finally { Pop-Location }
