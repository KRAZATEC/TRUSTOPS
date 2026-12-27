# T6 synthetic qualification · 26 December 2026

Run the [verification script](Verify.ps1) as described in the [runbook](README.md). The API suite uses synthetic identities and exercises the existing session and database boundaries. The actual Chromium upload runs against local TLS. The dispatch and acceptance services use signed credentials with in-process HTTPX test transports. The n8n images are checked separately against a loopback callback recorder.

| Check | Observed result |
|---|---|
| Isolation and migration | Upgrade, downgrade to 004_delivery, then clean upgrade passed. Two organizations, ten memberships, one shared identity and a removed uploader exercised role and tenant boundaries. |
| Storage | The T1 MinIO source pin accepted a signed upload, rejected altered content, a missing signed precondition, anonymous GET and a second PUT. Chromium verified and replaced a two-page synthetic PDF using browser-computed length and SHA-256. |
| R1 | An injected outbox failure rolled back confirmation. Twenty simultaneous confirmations produced one version, item, event and receipt. Signed dispatch and twenty duplicate deliveries produced one durable job and workflow run. A modified envelope was denied. |
| R2 | The real claim in provider build oj7w45zbby0v74eu9mnb5f5gz recovered after 30.76 seconds before retry backoff, within the 35-second limit. The test moved the retry availability forward after measuring recovery. A lost workflow response after the acceptance commit did not regress the accepted event or create a second job. |
| V1 | Owner and admin replacements were allowed. Other roles were denied. Missing and false acknowledgement failed. Competing replacement became stale, the previous job was cancelled, and the initial receipt remained recoverable. |
| V2 | The API rejected client storage coordinates and oversized requests. Injected missing, empty and null identities, multiple generations, delete markers, absent checksum, SDK checksum errors, wrong size, wrong generation and altered bytes all caused quarantine without publication. Suspended versioning prevented new grants and confirmation. |
| Regression | T3 workspace and Chromium build n44hxq41p2n1e7vna5t14kf4d and T5 delivery build n8ar35d61go5ni6l4sgoktt0r passed. The workflow-runtime target built. |

## Workflow checks

The official images are pinned by digest in Verify.ps1. A successful candidate test requires authentication failure with the wrong header, twenty valid callbacks with a stable job ID, and termination of the running n8n process before the response to a separate callback.

| Candidate | BuildKit run | Observations |
|---|---|---|
| 2.50.20 | k7twrm991cpadfh31bxo96vle | Passed import, publication, authentication, twenty callbacks and process stop. Offline import avoided the SQLite lock encountered with the server running. |
| 3.7.6 | rwg3dsr6hnn83qzy35ya9pv7b | Passed the same checks after initializing the active encryption key on first boot. An earlier run warned that internal runner mode is deprecated. The synthetic configuration uses it only inside the isolated test. |

## Limits

Provider run vpbz0cmy71cpvge9ci1rgcwra overlapped a separate n8n startup and returned 503 during duplicate delivery. The serial rerun passed with the same application limits. The cause of the transient 503 was not isolated. These runs do not establish sustained capacity.

The candidate test uses disposable per-instance keys, plain HTTP on isolated loopback and a callback recorder. Its forced process termination and the database lost-response test cover separate parts of R2. A combined deployment with real service TLS, live process failure and worker execution remains a release check. T7 covers extraction. T9 covers the final release drill.

Keep T0 and T1 exceptions open. The synthetic provider test uses a temporary admin account. It does not establish independent bucket-policy enforcement, pilot S3 permissions, browser grant expiry or physical orphan cleanup. No n8n runtime selection, production approval, vulnerability clearance or real-document authorization follows from these checks.

## Provider build inputs (SHA-256)

```
B7781D4E1F7FF573E933C714338C5E91157C0350D64F6A3A68471F9AB637E022 WF-01.json
2603317564DA458AB80CBB291FC34C0E1C5EE725B2DC377350FA67380A69376A wf01.py
C2D94202EE7F20F0463AD346908C508EBF1BF19E5C333E3095731F41FB93C882 005_intake.sql
CC4C51159BCA119AB9EA1853F2421A6B78EB92D9527D198F379396C76B4A9CA6 intake.py
7423FFE6ACC016D6B62D3386A121CA77345769303F0ADD1FD001940B05B47938 storage.py
D24B441552CD0427573A1D2708A536211B8B3708C4BC4BA17ACCEA29F8146D6A Evidence.tsx
FE97490E9CD7D449377F68EA9831F5DAE4C8F7451D48401E9C0F135CC6D14CBC test_intake.py
```
