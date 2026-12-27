docker build --progress=plain --no-cache-filter verify $PSScriptRoot
if ($LASTEXITCODE) { throw "T2 verification failed" }
