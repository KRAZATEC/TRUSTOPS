# T8 synthetic review evidence

## Three-version demonstration

Build `dgku1gkuv5l1z0cie35yes844` ran the v0.5 sequence in order with two organizations and ten memberships. The same subject contributed in A and viewed metadata in B. The following checks ran before independent role and concurrency fixtures.

| Source | Final outcome | SHA-256 |
| --- | --- | --- |
| A Atlas v1 | Approved, then superseded. Source denied | `8ef8747875d8167a2aff645dec4c1d1f508074e04aeb105a86cc4ed0b083f729` |
| B Beacon v1 | Approved and downloadable by B reviewer | `2c9aa3ce8bc28208e9bad7fac133673fafc4211d2ed28f54aed676e0be46fc56` |
| A Atlas v2 | Rejected after acknowledged replacement. Source denied | `5054ac5acf750c0914fc4820ff772107bc04f58c0438d3973932c69465c1a9b3` |

The check compared both page markers per PDF, the historical version's original bytes and page digests, one item per version, three successful jobs, matching observations, two approvals and one rejection. Version-filtered audit exposed confirmation, job acceptance, running attempt, scan, parse, publication and decision. Foreign job and version filters returned no rows.

## Checks

- Final review build `m7ig0kqntv62ebprnaoienu9a` repeated the sequence and browser checks using the API's configured signer. Both new tables enforced row security with no direct API table access. Replay retained the original grant deadline. Moving the synthetic receipt beyond expiry produced HTTP 410 without another issuance record.
- S2 passed for five roles in each organization. Tests covered ordinary and restricted visibility, own uploads, replacement, self-review, session ownership, suspended access, NO_TEXT, audit access, missing and foreign identifiers, attachment headers and generation-pinned bytes. The workspace suite covers membership administration and switching.
- S4 passed with two concurrent reviewers and two concurrent replacement confirmations. Each race produced one winner and one conflict. The predecessor retained a single decision and successor.
- Chromium passed inspection of mixed pages, signed download, approval, historical metadata, NO_TEXT guidance, audit filtering and a 390-pixel layout.
- T4 persistence passed in `n76ep5bpkfn57gba0jznq6ghb`. T6 provider passed in `utw1c1sf79t0x5xajby01t7a5`, including 20 duplicate deliveries, 30.36-second dispatch recovery and browser replacement. Two earlier provider runs returned HTTP 503 during duplicate delivery. The test now reuses a Node process per scenario and serializes only its pipe exchange. All 20 callers still execute the workflow code and submit independent authenticated backend requests. Service timeouts are unchanged.

- T3 workspace build `wbzeayahbkztzl8xsucqta1mt` passed identity, membership, audit, switching, desktop and mobile checks. T5 delivery build `vqpqmyhiedw6s49k7t8wgh3i9` passed wrong-tenant denial, job binding, lease recovery, replay, service permissions and migration round trips.

## Boundaries

These tests use local TLS, synthetic sessions, disposable MinIO and PostgreSQL, direct T5 delivery operations, a controlled clean scanner result and the confined T7 pypdf 7.4.2 parser. Live OIDC, ClamAV, n8n and deployed credential isolation are outside this review run. T0 and T1 remain open. Cleanup, restore and final release qualification remain T9 work.
