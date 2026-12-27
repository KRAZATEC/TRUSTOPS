# Compare isolated review builds to the preserved T9 inventories.
$ErrorActionPreference='Stop'
Push-Location (Join-Path $PSScriptRoot '..')
try {
  $dir='t9/candidate'
  $issues=[Collections.Generic.List[object]]::new()
  $summary=foreach($name in 'storage','postgres','clamav','mail','keycloak','n8n2','n8n3'){
    $path="$dir/services/$name.json"
    $candidate=Test-Path -LiteralPath $path
    if(!$candidate){$path="t9/requalification/services/$name.json"}
    $report=Get-Content -Raw -LiteralPath $path | ConvertFrom-Json -AsHashtable
    $results=$report.Results
    $required=@{storage='gobinary';mail='alpine';postgres='alpine';clamav='alpine';keycloak='redhat';n8n2='node-pkg';n8n3='node-pkg'}
    if(!$candidate -and $name -eq 'postgres'){$required.postgres='debian'}
    if($required[$name] -notin $results.Type){throw "Missing inventory for $name"}
    if($name -eq 'mail' -and 'gobinary' -notin $results.Type){throw 'Missing Mailpit binary'}
    if($candidate -and !$results.Packages){throw "Empty candidate inventory for $name"}
    $matchesFound=@($results | ForEach-Object {$_.Vulnerabilities} | Where-Object {$_})
    foreach($v in $matchesFound){
      $issues.Add([pscustomobject]@{component=$name;candidate=$candidate;package=$v.PkgName;version=$v.InstalledVersion;severity=$v.Severity;id=$v.VulnerabilityID;fix=$v.FixedVersion})
    }
    [pscustomobject]@{component=$name;candidate=$candidate;total=$matchesFound.Count
      critical=@($matchesFound | Where-Object Severity -eq CRITICAL).Count
      high=@($matchesFound | Where-Object Severity -eq HIGH).Count
      coverage=($results.Type -join '+');file=$path}
  }
  $summary | Export-Csv "$dir/summary.csv"
  $issues | Export-Csv "$dir/findings.csv"
  $summary | Format-Table -AutoSize
  $runs=@(Get-ChildItem "$dir/*-check-*.json" | ForEach-Object {Get-Content $_.FullName -Raw | ConvertFrom-Json} | Sort-Object utc)
  $runs | Select-Object utc,target,image,scanner,passed,seconds,canaryDetected | Export-Csv "$dir/results.csv"
  $failed=@()
  $secretScan=Get-Content "$dir/secrets.json" -Raw | ConvertFrom-Json
  if($secretScan.files -lt 100 -or $secretScan.rules -lt 6 -or $null -eq $secretScan.findings -or $secretScan.findings.Count){
    $failed+='secret scan'
  }
  $image=Get-Content "$dir/storage-image.txt" -ErrorAction SilentlyContinue
  if($image -notmatch '^sha256:[a-f0-9]{64}$' -or !$image){$failed+='image identity'}
  foreach($target in 'storage-check','provider-check','release-check','extraction-check'){
    $last=@($runs | Where-Object target -eq $target | Select-Object -Last 2)
    if($last.Count -ne 2 -or ($last | Where-Object {!$_.passed -or $_.canaryDetected -or $_.exit -ne 0 -or $_.image -ne $image})){
      $failed+=$target
    }
    if($target -eq 'extraction-check' -and $last.Count -eq 2){
      if(!$last[0].scanner -or $last[0].scanner -ne $last[1].scanner){$failed+='scanner identity'}
    }
  }
  $sources=@('t1/Remediation.Dockerfile','t3/Dockerfile','t9/Infrastructure.Dockerfile','t9/drill.py','t9/Verify.ps1','t9/CandidateReport.ps1','t9/BuildCandidates.ps1')
  $sources+=@('t9/Scan.ps1','t9/INFRASTRUCTURE.md')
  $sources+=@(Get-ChildItem $dir -File -Recurse | Where-Object Name -ne 'sha256.txt' | ForEach-Object {Resolve-Path -Relative $_.FullName})
  $sources | Sort-Object | ForEach-Object {"$((Get-FileHash -LiteralPath $_).Hash)  $_"} | Set-Content "$dir/sha256.txt"
  if($failed.Count){Write-Warning "Incomplete candidate checks $failed"}
  if($failed.Count -or ($summary | Where-Object {!$_.candidate -or $_.total})){throw 'Infrastructure review remains blocked'}
  Write-Warning 'Independent review, combined rehearsals and signed decisions remain mandatory.'
} finally {Pop-Location}
