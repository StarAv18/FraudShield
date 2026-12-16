> See [the current release checklist](reports/implementation_progress.md). Entries below are historical.

# FraudShield • 2026-12-15

|Milestone|Evidence and remaining work|
|---|---|
|M01|FastAPI, Alembic PostgreSQL and Next.js. Six seeded cases. Static Pages branch built.|
|M02|Sparkov access denied by cloud proxy, HTTP 403. Full ingest and licence verification pending.|
|M03|History and replay tests passed on generated rows. Full-size parity pending.|
|M04|84 generated-data fold runs across baselines, ablation, candidates and repeated seeds. No benchmark scores.|
|M05|Offline blend, sigmoid, budget sweep exercised. No authorized policy selected for live use.|
|M06|Full evaluation, slices and paired day cost intervals implemented but unrun. No holdout report or measured plots.|
|M07|Fixture API and review tests passed. Session-level locking. Catalog in code. No trained-bundle endpoint, TreeSHAP or trained replay.|
|M08|Browser smoke passed. Static reviews simulated. Lab uses six labelled scenarios. No measured curve dashboard.|
|M09|See reports/reliability.md. More outage, drift and browser reconnection drills needed.|
|M10|Public release is browser-only. Server is private. No public database, external payments or automatic retraining.|

Compose database outage, independent backup restore and API restart drills passed. See reports/reliability.md.

Model Lab · Browser-only ZIP training, evaluation and JSON export passed generated-data checks. Uploaded archive evaluation and verification of Render and Neon remain open.
Render image built and passed local PostgreSQL browser checks after correcting file ownership.
