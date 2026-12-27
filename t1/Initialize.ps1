$ErrorActionPreference = 'Stop'
$privateDir = Join-Path $PSScriptRoot 'private'
New-Item -ItemType Directory -Force -Path $privateDir | Out-Null
foreach ($secretName in 'pg_password', 'minio_password', 'n8n_key') {
    $path = Join-Path $privateDir $secretName
    if (Test-Path -LiteralPath $path) { continue }
    $bytes = [Security.Cryptography.RandomNumberGenerator]::GetBytes(32)
    $secret = [Convert]::ToHexString($bytes)
    $stream = [IO.File]::Open($path, [IO.FileMode]::CreateNew)
    try {
        $stream.Write([Text.Encoding]::ASCII.GetBytes($secret))
    } finally {
        $stream.Dispose()
    }
}
