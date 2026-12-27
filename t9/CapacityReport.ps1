$ErrorActionPreference='Stop'
$output=Join-Path $PSScriptRoot 'requalification'
$reports=Get-ChildItem $output -Filter 'capacity-check-*.json' | Sort-Object LastWriteTime
$samples=foreach($file in $reports) {
    $record=Get-Content -LiteralPath $file.FullName -Raw | ConvertFrom-Json
    $lines=@($record.checks)
    $extra=Join-Path $output ($file.BaseName+'.log')
    if(Test-Path $extra){$lines+=Get-Content $extra}
    foreach($line in $lines) {
        if($line -match " ([AB]) ([12]) (\d+) (\{.*\}) succeeded$") {
            $tenant=$Matches[1]
            $width=[int]$Matches[2]
            $job=[int]$Matches[3]
            $stages=$Matches[4].Replace("'",'"') | ConvertFrom-Json
            [pscustomobject]@{run=$record.utc;completeRun=$record.passed;tenant=$tenant;concurrency=$width;job=$job;claim=$stages.claim;read=$stages.get;scan=$stages.scan;jitterChecksParse=$stages.jitter_checks_parse;publish=$stages.complete;total=$stages.total}
        }
    }
}
if(!$samples){throw 'No capacity samples'}
$samples | Export-Csv (Join-Path $output 'timings.csv')
$summary=foreach($group in ($samples | Group-Object run,tenant,concurrency)) {
    $rows=@($group.Group | Sort-Object total)
    $first=$rows[0]
    $valid=$rows.Count -eq 20 -and ($rows.job | Sort-Object -Unique).Count -eq 20 -and $rows[-1].total -le 105
    [pscustomobject]@{utc=$first.run;tenant=$first.tenant;concurrency=$first.concurrency;jobs=$rows.Count;p95=$rows[[math]::Ceiling(.95*$rows.Count)-1].total;maximum=$rows[-1].total;passed=$valid}
}
$summary | Export-Csv (Join-Path $output 'capacity.csv')
$summary | Format-Table
if(!$record.passed -or @($summary | Where-Object {$_.utc -eq $record.utc -and $_.passed}).Count -ne 4) {throw 'Latest capacity check is incomplete'}
