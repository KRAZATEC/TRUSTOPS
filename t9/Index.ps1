$ErrorActionPreference='Stop'
Push-Location (Join-Path $PSScriptRoot '..')
try {
    $runs=Get-ChildItem t9/requalification/*.json | Where-Object BaseName -Match '^(verify|[a-z]+-check)-[0-9a-f]{32}$' | ForEach-Object {
        $run=Get-Content -LiteralPath $_.FullName -Raw | ConvertFrom-Json
        [pscustomobject]@{utc=([datetime]$run.utc).ToUniversalTime().ToString('o');target=$run.target;passed=$run.passed;elapsed=$run.seconds;canary=$run.canaryDetected;file=$_.Name}
    }
    $runs | Sort-Object utc | Export-Csv -Path t9/requalification/results.csv
    $runs | Sort-Object utc | Group-Object target | ForEach-Object {
        $latest=@($_.Group | Select-Object -Last 2)
        [pscustomobject]@{target=$_.Name;attempts=$_.Count;twoLatestPass=($latest.Count -eq 2 -and !($latest | Where-Object {!$_.passed}))}
    } | Format-Table
    $roots=@(Get-ChildItem -Directory -Filter 't?') + @(Get-Item docs/v0.5)
    $files=$roots | Get-ChildItem -Recurse -File | Where-Object { $_.FullName -notmatch '\\(private|node_modules|__pycache__)\\' -and $_.Name -ne 'sha256.txt' }
    $files | Sort-Object FullName | ForEach-Object {
        "$((Get-FileHash -Algorithm SHA256 -LiteralPath $_.FullName).Hash)  $(Resolve-Path -Relative $_.FullName)"
    } | Set-Content -Encoding utf8 t9/requalification/sha256.txt
} finally { Pop-Location }


