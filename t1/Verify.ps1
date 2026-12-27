$ErrorActionPreference = 'Stop'
$manifest = Join-Path $PSScriptRoot 'compose.yaml'
docker compose -f $manifest config --quiet
if ($LASTEXITCODE) { throw 'Invalid Compose configuration' }
$isolated = docker network inspect trustops-t1_lab --format '{{.Internal}}'
if ($isolated -ne 'true') { throw 'Expected an internal lab network' }
$version = docker compose -f $manifest exec -T postgres psql -U postgres -d synthetic -v ON_ERROR_STOP=1 -Atq -c 'BEGIN; CREATE EXTENSION vector; SELECT current_setting($$server_version_num$$), extversion FROM pg_extension WHERE extname = $$vector$$; ROLLBACK;'
if ($version -ne '180007|0.8.7') { throw "PostgreSQL/pgvector version check failed: $version" }
Write-Output "PostgreSQL and pgvector $version"
$issuerVerified = $false
$deadline = [DateTime]::UtcNow.AddMinutes(15)
do {
    $response = docker compose -f $manifest exec -T identity bash -ec 'exec 3<>/dev/tcp/identity/8080; printf "GET /realms/synthetic/.well-known/openid-configuration HTTP/1.0\r\nHost: identity:8080\r\n\r\n" >&3; cat <&3' 2>$null
    $issuerVerified = [bool]($response | Select-String -SimpleMatch '"issuer":"http://identity:8080/realms/synthetic"' -Quiet)
    if ($issuerVerified) { break }
    Start-Sleep -Seconds 10
} while ([DateTime]::UtcNow -lt $deadline)
if (-not $issuerVerified) { throw 'Synthetic issuer unavailable' }
Write-Output 'Synthetic OIDC issuer confirmed'
$mailHealth = docker inspect trustops-t1-mail-1 --format '{{.State.Health.Status}}'
if ($mailHealth -ne 'healthy') { throw 'Mailpit not ready' }


