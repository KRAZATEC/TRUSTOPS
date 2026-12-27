$ErrorActionPreference='Stop'
Push-Location (Join-Path $PSScriptRoot '..')
try {
    $out='t9/requalification'
    docker build --target service-reports --progress plain --output "type=local,dest=$out/services" -f t3/Dockerfile .
    if($LASTEXITCODE){throw 'Incomplete service scan'}
    $issues=[Collections.Generic.List[object]]::new()
    $summary=foreach($service in 'storage','postgres','mail','clamav','keycloak','n8n2','n8n3'){
        $report=Get-Content "$out/services/$service.json" -Raw | ConvertFrom-Json -AsHashtable
        if(!$report.Results){throw "Missing results for $service"}
        $rows=@($report.Results | ForEach-Object {$_.Vulnerabilities} | Where-Object {$_})
        foreach($v in $rows){
            $issues.Add([pscustomobject]@{component=$service;package=$v.PkgName;version=$v.InstalledVersion;severity=$v.Severity;id=$v.VulnerabilityID;fix=$v.FixedVersion})
        }
        [pscustomobject]@{service=$service;date=$report.CreatedAt;coverage=(($report.Results.Type | Sort-Object -Unique) -join '+')
          total=$rows.Count;critical=@($rows | Where-Object Severity -eq 'CRITICAL').Count
          high=@($rows | Where-Object Severity -eq 'HIGH').Count}
    }
    $issues | Export-Csv "$out/service-findings.csv"
    $summary | Export-Csv "$out/service-scan.csv"
    $summary | Format-Table -AutoSize
    if($summary | Where-Object total){throw 'Service findings require review'}
} finally {Pop-Location}
