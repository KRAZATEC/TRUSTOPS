# T9 release evidence

See [infrastructure review builds](INFRASTRUCTURE.md) for the follow-up MinIO, PostgreSQL, ClamAV and Mailpit tests. The commands below reproduce the reference configuration.

**M1 release blocked.** See [remediation and current evidence](REMEDIATION.md), [operator recovery](RECOVERY.md) and [new runs](requalification/results.csv). The [initial qualification](QUALIFICATION.md), [original run index](results.csv) and [original hashes](sha256.txt) describe the pre-remediation baseline.

## Reproduce from the repository root

Use PowerShell 7 with Docker Desktop in Linux mode. Record machine, background load, Docker allocation and available disk before the capacity run. Compare to [environment.json](environment.json). The checked-in fixtures use empty temporary databases, new process credentials, isolated loopback storage and external networking disabled during tests. Dependency retrieval and antivirus updates require network access in separate build stages.

```powershell
docker build -f t1/Minio.Dockerfile -t trustops-t6-minio t1
.\t9\Verify.ps1 -Refresh
.\t9\Scan.ps1
.\t9\ServiceScan.ps1
docker build --target worker-reports --output type=local,dest=t9/requalification/corpus --progress plain -f t3/Dockerfile .
.\t9\Requalification.ps1
```

The verifier runs each independent target twice by default. Each database run bypasses caching of the test step and starts with an empty cluster. Dependency layers may be cached. To repeat just the offline recovery drill use `.\t9\Verify.ps1 -Targets release-check`. Use `-Runs 1` for diagnosis. After environment review run `.\t9\Verify.ps1 -Targets capacity-check -CapacityReviewed` followed by `.\t9\CapacityReport.ps1`. The capacity run uses the refreshed layer and checks signature age on every scan. Stop on a capacity failure. Never increase lease time or the 105-second target to make a run pass.

Each JSON record contains a unique filename, UTC start, elapsed seconds, exact Docker command, exit status, log marker flag and a filtered transcript. Runs made in separate invocations restart round numbers. Order by UTC. Failed attempts stay in the index. The first release-check entry with an empty transcript is a Docker engine connection failure. A successful process with a missing PASS marker or a detected canary fails the verifier. Inspect the required outputs for each stage before signing. Two successful runs of a component cannot by themselves pass M1.

If a command raises an exception, retain its failed evidence. The capacity reporter writes partial timings before raising on an incomplete run. The scanner records findings before raising. Continue the independent checks serially after a failure. The requalification summary checks the latest two attempts per suite, the worker corpus, service and application inventories and the credential pattern results. Run the indexer independently to preserve the record even when the gate is blocked. The current capacity stop requires a reviewed environment before repeating V7.

[Scan.ps1](Scan.ps1) checks source and evidence for six credential patterns, reports only locations and excludes private directories, package trees, binary PDFs and raw application scanner reports. The pinned Trivy tool obtains its advisory database separately and examines mounted application and worker root filesystems plus the web dependency lockfile with networking disabled. Raw reports are under [scan-output](requalification/scan-output) and [services](requalification/services). The scan script raises an error on findings. Review all matches and exceptions before acceptance. A negative pattern check provides limited assurance. It cannot certify every credential type or all deployed log sinks.

[Index.ps1](Index.ps1) records run results and hashes the source and evidence pack excluding private material, generated dependency trees and the hash file itself. Rebuild the index after any changes. Preserve the evidence according to the synthetic retention rules, then remove it at teardown. Do not retain signed URLs or backups as release artifacts.

