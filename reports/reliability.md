> Historical fixture report. See [current comparison](model_comparison.md) and [live deployment](deployment_verification.md).

# Fixture run • 2026-12-15

Linux cloud machine, AMD EPYC 9V45, Python 3.11.18, Node 24.22.3, PostgreSQL 16.10, Uvicorn single process, local HTTP. Reproduce with README development setup and python scripts/load.py. Each run has 20 warmups, 100 isolated sessions, repeated UTC time, 1,000 unique payment IDs and rule explanations. [Raw results](load.json) include client peak memory. No estimate of end-user internet latency or trained-model speed follows from these measurements.

|Concurrency|p50 ms|p95 ms|p99 ms|Requests/s|Errors|
|---|---:|---:|---:|---:|---:|
|1|3.43|5.06|7.39|267.64|0|
|10|28.09|39.48|45.71|351.23|0|

Nine pytest cases passed. test_concurrency sent 20 copies and observed one persisted decision. test_failure forced a scorer exception and verified 503 with an empty feed. test_review checked unauthenticated and stale writes. test_history checked ties, future events, edges and zero mean. Other checks cover validation, changed IDs, late arrivals, session isolation and thresholds. Starlette warned about future TestClient HTTPX support.

Chromium smoke passed on static and API builds. An initial immediate viewport assertion failed during chart resize. Waiting 500 ms for layout before checking width fixed the smoke timing. No proof of uninterrupted streaming, outage recovery, trained scoring, server peak memory, or production suitability. The public site stores records only on the visitor's device.

## Compose recovery drills

The three containers started with PostgreSQL 16.10. In this cloud network the Docker builds used the host CA bundle mounted as an optional BuildKit secret named ca. The API verified TLS with pip's explicit CA option. No proxy certificates are committed. Playwright passed on the packaged app at port 3100.

A pg_dump archive restored to an isolated restore_check database with 13 events across two sessions. Restarting the API and reseeding the second session preserved exactly six events. Stopping the database caused /api/health/ready to return HTTP 503 and a retry message. After database restart, readiness and Playwright passed again. This covers a local outage only. Remote failover, data corruption, connection timeouts and stale model recovery remain untested.

## Browser model checks

A generated ZIP with 5,000 training and 1,000 test rows exercised CSV quoting, cutoff selection, browser download and rejection of overlapping periods. Reproduce from web with node model-smoke.mjs and the local site URL. Chromium also completed a generated 1,296,675-row training and 555,719-row test run. These rows were generated locally to test scale. Neither check establishes performance on Sparkov. The uploaded ZIP exceeded the 32 MiB workspace transfer limit.

The Render Dockerfile built locally. The first image failed to import the API because mode-0700 directories were owned by root. Assigning the copied application files to runtime UID 10001 fixed the failure. With local PostgreSQL substituted for the Neon-only launcher, Alembic, readiness, checkout and model browser tests passed in the rebuilt image. Hosted Neon TLS and Render service status remain unverified.
