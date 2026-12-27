# Produce an evidence summary. This script has no authority to approve a release.
$ErrorActionPreference='Stop'
Push-Location (Join-Path $PSScriptRoot '..')
try {
  $out='t9/requalification'
  $targets='identity-check','transport-check','verify','evidence-check','delivery-check','provider-check','lifecycle-check','extraction-check','release-check','storage-check','capacity-check'
  $summary=foreach ($stage in $targets) {
    $runs=@(Get-ChildItem -Path "$out/$stage-*.json" | ForEach-Object {
      Get-Content -LiteralPath $_.FullName -Raw | ConvertFrom-Json
    } | Sort-Object utc)
    $latest=@($runs | Select-Object -Last 2)
    $passed=@($latest | Where-Object { $_.target -eq $stage -and $_.exit -eq 0 -and $_.passed -and !$_.canaryDetected }).Count
    [pscustomobject]@{suite=$stage;attempts=$runs.Count;passesInLastTwo=$passed;repeatPassed=($passed -eq 2)}
  }
  $summary | Export-Csv "$out/summary.csv"
  $summary | Format-Table
  $images=foreach ($image in 'runtime','worker','workflow','delivery','extraction','web') {
    $report=Get-Content "$out/scan-output/$image.json" -Raw | ConvertFrom-Json -AsHashtable
    $packages=@($report.Results | ForEach-Object {$_.Packages} | Where-Object {$_})
    $findings=@($report.Results | ForEach-Object {$_.Vulnerabilities} | Where-Object {$_})
    if(!$packages.Count){throw "No inventory for $image"}
    if($image -ne 'web'){
      if('PyJWT' -notin $packages.Name -or ($packages | Where-Object Name -eq 'PyJWT').Version -ne '2.15.1'){
        throw "Unexpected PyJWT for $image"
      }
      if('pip' -in $packages.Name){throw "Package manager included in $image"}
    }
    [pscustomobject]@{component=$image;scanner=$report.Trivy.Version;date=$report.CreatedAt;packages=$packages.Count;findings=$findings.Count}
  }
  $images | Export-Csv "$out/application-scan.csv"
  $images | Format-Table
  $blocked=@($summary | Where-Object {!$_.repeatPassed} | ForEach-Object {$_.suite})
  if($images | Where-Object findings){$blocked+='application advisories'}
  $secrets=Get-Content "$out/secrets.json" -Raw | ConvertFrom-Json
  if($secrets.files -lt 100 -or $secrets.rules -lt 6 -or $null -eq $secrets.findings -or $secrets.findings.Count){
    $blocked+='secret scan'
  }
  foreach($service in 'storage','postgres','mail','clamav','keycloak','n8n2','n8n3'){
    $report=Get-Content "$out/services/$service.json" -Raw | ConvertFrom-Json -AsHashtable
    if(!$report.Results -or ($report.Results | Where-Object {$_.Vulnerabilities.Count})){
      $blocked+="service scan ($service)"
    }
  }
  foreach($version in '7.0.1','7.4.2'){
    $path="$out/corpus/$version.json"
    $report=if(Test-Path -LiteralPath $path){Get-Content $path -Raw | ConvertFrom-Json}
    if($report.version -ne $version -or $report.cases.Count -ne 44 -or ($report.cases | Where-Object {!$_.ok})){
      $blocked+="worker corpus ($version)"
      continue
    }
    $reference=Get-Content "t7/results/$version.json" -Raw | ConvertFrom-Json
    if($report.wheel -ne $reference.wheel -or (Compare-Object $reference.cases $report.cases -Property case,input_sha256,output_hash,ok)){
      $blocked+="worker regression ($version)"
    }
  }
  & .\t9\Index.ps1
  if($blocked.Count){throw "Release blocked. Review $($blocked -join ', ')."}
  Write-Warning 'Component checks only. Service findings, deployment evidence and independent decisions must be reviewed separately.'
} finally { Pop-Location }
