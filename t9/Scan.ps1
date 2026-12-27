param([switch]$SecretsOnly,[switch]$Candidate)
$ErrorActionPreference='Stop'
Push-Location (Join-Path $PSScriptRoot '..')
try {
  $files=Get-ChildItem -Directory -Filter 't?' | Get-ChildItem -Recurse -File | Where-Object { $_.FullName -notmatch '\\(private|node_modules|__pycache__|scan-output)\\' -and $_.Extension -notin '.pyc','.pdf' }
  if($files.Count -lt 100){throw 'Source inventory incomplete'}
  $patterns=@('-----BEGIN (?:RSA |OPENSSH |EC )?PRIVATE KEY-----','AKIA[A-Z0-9]{16}','gh[pousr]_[A-Za-z0-9]{36,}','eyJ[\w-]{20,}\.[\w-]{20,}\.[\w-]{20,}','X-Amz-Signature=[a-f0-9]{64}','://[^/\s:@]+:[^/\s@]{8,}@')
  $hits=@($files | Select-String -Pattern $patterns -CaseSensitive | ForEach-Object { "$(Resolve-Path -Relative $_.Path) line $($_.LineNumber)" })
  if($Candidate -and !$SecretsOnly){throw 'For candidate images run BuildCandidates.ps1'}
  $out=if($Candidate){'t9/candidate'}else{'t9/requalification'}
  New-Item -ItemType Directory -Force -Path $out | Out-Null
  [ordered]@{utc=[datetime]::UtcNow.ToString('o');files=$files.Count;rules=$patterns.Count;findings=$hits} | ConvertTo-Json | Set-Content "$out/secrets.json"
  if($SecretsOnly){if($hits.Count){throw 'Review possible secrets'};return}
  docker build --progress plain --target reports-t9 --output "type=local,dest=$out/scan-output" -f t3/Dockerfile .
  if ($LASTEXITCODE) {throw 'Advisory scan unavailable'}
  $findings=foreach($name in 'runtime','worker','web','delivery','workflow','extraction'){
    $report=Get-Content "$out/scan-output/$name.json" -Raw | ConvertFrom-Json -AsHashtable
    if(!$report.Results){throw "No coverage for $name"}
    if($name -ne 'web' -and ('os-pkgs' -notin $report.Results.Class -or 'python-pkg' -notin $report.Results.Type)){throw "Incomplete scan for $name"}
    foreach($target in $report.Results){
      foreach($v in $target.Vulnerabilities){
        [ordered]@{image=$name;package=$v.PkgName;version=$v.InstalledVersion;id=$v.VulnerabilityID;severity=$v.Severity;fix=$v.FixedVersion}
      }
    }
  }
  ConvertTo-Json -InputObject @($findings) | Set-Content "$out/advisories.json"
  if($hits.Count -or $findings.Count){throw 'Findings require disposition'}
} finally { Pop-Location }
