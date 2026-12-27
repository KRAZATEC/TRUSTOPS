param([ValidateSet('storage','pg','tools')][string[]]$Targets=@('storage','pg','tools'))
$ErrorActionPreference='Stop'
Push-Location (Join-Path $PSScriptRoot '..')
try {
    $out='t9/candidate'
    New-Item -ItemType Directory -Force $out | Out-Null
    if('storage' -in $Targets){
        docker build -f t1/Remediation.Dockerfile -t trustops-minio:review --progress plain t1 2>&1 |
            ForEach-Object {$_.ToString()} | Tee-Object -FilePath "$out/minio-build.log"
        if($LASTEXITCODE){throw 'MinIO review build failed'}
    }
    foreach($target in $Targets){
        if($target -eq 'tools'){
            docker build --target clamav -t trustops-clamav:review -f t9/Infrastructure.Dockerfile t1
            if($LASTEXITCODE){throw 'ClamAV review build failed'}
        }
        $image=$null
        if($target -eq 'storage'){
            $image=docker image inspect trustops-minio:review --format '{{.Id}}'
            if($LASTEXITCODE -or !$image){throw 'Candidate image missing'}
        }
        docker build --progress plain --target "$target-reports" --output "type=local,dest=$out/services" -f t9/Infrastructure.Dockerfile t1 2>&1 |
            ForEach-Object {$_.ToString()} | Tee-Object -FilePath "$out/$target.log"
        if($LASTEXITCODE){throw "Candidate scan failed for $target"}
        if($target -eq 'storage'){
            if((docker image inspect trustops-minio:review --format '{{.Id}}') -ne $image){throw 'Candidate image changed'}
            $image | Set-Content "$out/storage-image.txt"
        }
    }
} finally {Pop-Location}
