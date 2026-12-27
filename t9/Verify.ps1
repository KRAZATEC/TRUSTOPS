param([ValidateSet('identity-check','transport-check','verify','evidence-check','delivery-check','provider-check','lifecycle-check','extraction-check','release-check','storage-check','capacity-check')][string[]]$Targets=@('identity-check','transport-check','verify','evidence-check','delivery-check','provider-check','lifecycle-check','extraction-check','release-check','storage-check','capacity-check'),
[ValidateRange(1,10)][int]$Runs=2,[switch]$Refresh,[switch]$CapacityReviewed,[switch]$ReviewMinio)
$ErrorActionPreference='Stop'
Push-Location (Join-Path $PSScriptRoot '..')
try {
  $out='t9/requalification'
  if($ReviewMinio){
    if(!$PSBoundParameters.ContainsKey('Targets')){$Targets=@('storage-check','provider-check')}
    if($Targets | Where-Object {$_ -notin 'storage-check','provider-check','extraction-check','release-check'}){throw 'Unsupported MinIO review target'}
    $out='t9/candidate'
    $image=docker image inspect trustops-minio:review --format '{{.Id}}'
    if($LASTEXITCODE -or $image -notmatch '^sha256:[a-f0-9]{64}$'){throw 'Build the review artifact first'}
  }
  New-Item -ItemType Directory -Force -Path $out | Out-Null
  if(!$ReviewMinio -and !$PSBoundParameters.ContainsKey('Targets') -and !$CapacityReviewed){
    $Targets=@($Targets | Where-Object {$_ -ne 'capacity-check'})
    Write-Warning 'Running independent checks. V7 remains blocked until host review.'
  }
  if($Targets -contains 'capacity-check' -and !$CapacityReviewed) {
    throw 'V7 requires a reviewed environment after the memory stop. Use -CapacityReviewed only after review or select other targets.'
  }
  $failed=@()
  foreach ($run in 1..$Runs) {
    foreach ($stage in $Targets) {
      $id=[guid]::NewGuid().ToString('N')
      $start=[datetime]::UtcNow
      if($stage -eq 'capacity-check'){
        $hostRecord=[ordered]@{utc=$start.ToString('o');machine=(Get-CimInstance Win32_ComputerSystem | Select-Object Model,TotalPhysicalMemory)
          os=(Get-CimInstance Win32_OperatingSystem | Select-Object Caption,Version,FreePhysicalMemory)
          disk=(Get-PhysicalDisk | Select-Object MediaType);cpu=(Get-CimInstance Win32_Processor | Select-Object Name,LoadPercentage)
          docker=(docker info --format '{{.ServerVersion}} {{.MemTotal}} {{.NCPU}}')
          storage='Disposable BuildKit writable mount for PostgreSQL and MinIO, tmpfs for ephemeral credentials'}
        if(!$hostRecord.docker){throw 'Missing Docker inventory'}
        $hostRecord | ConvertTo-Json | Set-Content "$out/environment-$id.json"
      }
      # Both repeats use the same refreshed snapshot. Each scan checks its age.
      $filter=if ($Refresh -and $run -eq 1 -and $stage -eq 'extraction-check') {"fresh,$stage"} else {$stage}
      $options=@('build','--target',$stage,'--progress=plain','--output=type=cacheonly','--no-cache-filter',$filter,'--build-arg','T5_REALTIME=1','-f','t3/Dockerfile','.')
      if($ReviewMinio){$options=@('build','--build-arg','LAB_MINIO=trustops-minio:review','--build-arg','T9_RESTRICTED=1')+$options[1..($options.Count-1)]}
      if($ReviewMinio -and $stage -eq 'extraction-check'){
        $scanner=docker image inspect trustops-clamav:review --format '{{.Id}}'
        if($LASTEXITCODE -or !$scanner){throw 'Build the review scanner first'}
        $options=@('build','--build-arg','LAB_CLAMAV=trustops-clamav:review')+$options[1..($options.Count-1)]
      }
      $lines=[Collections.Generic.List[string]]::new()
      $leak=$false
      & docker @options 2>&1 | ForEach-Object {
        $line=$_.ToString()
        if($line -match 'X-Amz-Signature=|Bearer eyJ|BEGIN (RSA )?PRIVATE KEY|Internal review canary|policy\.pdf|@example\.com|Atlas v1 ONE') {$leak=$true}
        elseif($line -match 'TimeoutExpired:') {$lines.Add('Subprocess timeout')}
        elseif($line -match '^#\d+ [\d.]+ (?!.*https?://).*( PASS|^PASS|Atlas v[12] |Beacon v1 |T9 |AssertionError|Error:|File "/work/|ERROR:|Traceback|FAILED|signature age)' -or $line -match '^ERROR: failed to build:') {
          $lines.Add($line.Substring(0,[math]::Min(280,$line.Length)))
        }
      }
      $exit=$LASTEXITCODE
      $ok=($exit -eq 0 -and !$leak -and ($lines -match ' PASS').Count -gt 0)
      if($ReviewMinio){
        $current=docker image inspect trustops-minio:review --format '{{.Id}}'
        if($current -ne $image){throw 'Review image changed during verification'}
        if($stage -eq 'storage-check'){
          $ok=$ok -and ($lines -match 'T9 pinned older bytes').Count -eq 1 -and ($lines -match 'T9 signed GET').Count -eq 1
          $ok=$ok -and ($lines -match 'T9 replication metadata').Count -eq 1
        }
      }
      $record=[ordered]@{target=$stage;round=$run;utc=$start.ToString('o');seconds=[math]::Round(([datetime]::UtcNow-$start).TotalSeconds,2);command=('docker '+($options -join ' '));exit=$exit;canaryDetected=$leak;passed=$ok;checks=$lines}
      if($ReviewMinio){$record['image']=$image}
      if($ReviewMinio -and $stage -eq 'extraction-check'){
        if((docker image inspect trustops-clamav:review --format '{{.Id}}') -ne $scanner){throw 'Scanner image changed'}
        $record['scanner']=$scanner
      }
      $record | ConvertTo-Json -Depth 4 | Set-Content -Encoding utf8 "$out/$stage-$id.json"
      Write-Output "$stage $run passed=$ok $id"
      if(!$ok){$failed+=$stage; if($stage -eq 'capacity-check'){throw 'Capacity blocked. Stop claims.'}}
    }
  }
  if($failed.Count){throw "Blocked checks $failed"}
} finally {Pop-Location}

