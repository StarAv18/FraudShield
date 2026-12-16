# Install, serve and roll back FraudShield

## Hosted Sparkov scoring

The canonical [Render service](https://fraudshield-demo-xp7b.onrender.com/) uses the existing Neon project, Dockerfile.render and deploy/start-render.py. The supervisor migrates first, checks the older XGBoost lab bundle when configured, runs FastAPI on loopback and serves the Next.js standalone build on the public port. Set DATABASE_URL to a **direct** Neon URL in Render, keep ANALYST_KEY private and at least 32 characters, and leave FRAUDSHIELD_MODE unset for ML. The supervisor requires certificate verification. Training happens elsewhere.

## Local development

Use Python 3.11, Node 24, PostgreSQL 16 and a dedicated empty local database. Set DATABASE_URL to a SQLAlchemy postgresql+psycopg URL. Never point tests at a deployed database. The historical bundle test removes its own local test row. Generate a random ANALYST_KEY for local tests. In a virtual environment at the repository root run

```sh
export PYTHONPATH=src
python -m pip install -r requirements.txt
python -m alembic upgrade head
python -m pytest -q
FRAUDSHIELD_MODE=FIXTURE python -m uvicorn fraudshield.api:app --port 8100 --no-access-log
```

In another terminal run `cd web && npm ci && npm run dev`. Use http://localhost:3000 and check the Fixture badge. A local demo without historical weights cannot run the historical hosted endpoints. The static private ZIP experiment allows up to 300 MiB per archive, 650 MB per CSV and 50,000 rows per day. The worker can evaluate a trusted ZIP locally. For Playwright set CHROME to your Chromium path, then from web run `node smoke.mjs http://localhost:3000` with the same local analyst key and `node model-smoke.mjs http://localhost:3000`. For ML also run `node release-smoke.mjs http://localhost:3000` in a new workspace. Never use a privileged token for the latter test.

## Offline model release

1. Check the CC0 [Sparkov source](https://www.kaggle.com/datasets/kartik2112/fraud-detection) against [hashes](../reports/eda/integrity.json). Keep the ZIP outside version control. Install CPU extras with `python -m pip install -r requirements-ml.txt --extra-index-url https://download.pytorch.org/whl/cpu`. Use an isolated candidate checkout. CI and the Docker service do not require these extras.
2. To rebuild manually run each Python script in order with PYTHONPATH=src, OMP_NUM_THREADS=3 and OPENBLAS_NUM_THREADS=1. Start with `python scripts/prepare.py /private/archive.zip`, then run scripts/eda.py, candidates.py, `python scripts/context_model.py /private/archive.zip`, select_release.py and package_release.py from scripts using Python at the repository root. Only load trusted, locally trained joblib files. The public repo has no private weights. Timestamps, commit references and timing measurements mean rebuilt packages have different checksums.
3. `bash scripts/retrain.sh /private/archive.zip` automates these steps and checks regressions against the incumbent selection results. `python scripts/feedback.py` separately quarantines the latest complete analyst labels, excluding seeded scenarios. Its digest identifies the local snapshot. Do not merge automatically. Verify maturity, provenance, coverage of approvals and a legitimate sampling design. The automated rebuild currently uses Sparkov only. The legacy fraudshield.cli and standalone train_history.py experiments are separate.
4. Assign a new version in the offline exporter for every candidate intended for an existing database. Review the changed pin, manifest, data boundaries, subgroup errors and calibration. Keep the old envelope for rollback. Run `python scripts/install_release.py` against the **local** migrated database to install the matching private package and verify byte equality. Start Uvicorn without fixture mode. Rerun tests and screenshots. Local ML must use the pin generated for that package. Never overwrite the incumbent row with a new payload.
5. For approved promotion install the validated immutable row on Neon using the same bound-parameter installer over a trusted connection. Push the checked code and pin together. Manually deploy that commit to the existing Render service. Check ready, version, preview, payment, challenge, SSE, review and replay. Use aggregate metrics only in public reports. For static fallback build with `PAGES=1 NEXT_PUBLIC_STATIC=1 npm run build` in web and publish only out plus .nojekyll on gh-pages. Keep the Render link visible.
6. Roll back by redeploying a compatible image and prior pinned bundle. Sparkov-5 uses schema v3. Commit accb0f6 pins the previous sparkov-4 release on the same schema. A pre-v3 migration runner cannot interpret revision v3. For an older rollback, build a forward-compatible recovery image retaining the latest migration files, test on a copy, and preserve audit tables. Never drop customer records. No rollback drill was run on the live database.

## API contract

Routes below include the frontend proxy prefix. For direct local FastAPI omit /api. Use a generated UUID in X-Session on private requests and treat it as a capability. Never send real credentials in example bodies. The server accepts up to 120 POSTs per workspace per minute per process.

|Route|Meaning|
|---|---|
|GET /api/health/live and /api/health/ready|Process and database/model readiness|
|GET /api/model/info and /api/model/version|Catalog, benchmark curves and compact release identity respectively|
|POST /api/seed|Create six synthetic rows in an empty session|
|POST /api/model/compare|Same payload and features as checkout, no payment write|
|POST /api/transactions|Return original on identical retry. Changed body or a late arrival conflicts. Review requires verification or escalation|
|GET /api/transactions and /api/transactions/{id}|Search with q, action, offset, limit ≤500. Receipts contain attempts and audit history|
|POST /api/verify|event_id, attempt starting at 1, result pass or fail. Five-minute window from processing time. Third failure escalates|
|POST /api/reviews|Bearer analyst credential, event_id, version (existing review count), note and outcome Fraud, Legitimate, Investigate or Verification pending|
|GET /api/stream?workspace=UUID|SSE revision invalidations. Avoid logging capability URLs|
|GET /api/monitoring|Last 500 events, PSI, latency, missing scores, errors, reviewed Brier and status|
|GET /api/model|Historical scores only. Synthetic query values may appear in access logs|

Example checkout JSON

```json
{"event_id":"00000000-0000-4000-8000-000000000099","demo_card_id":"Maya Chen","merchant_id":"Blue Bottle","amount_cents":70000,"event_time":"2026-01-06T23:00:00Z"}
```

Malformed input returns 422, unauthorized review 403, stale versions 409 and excessive calls 429. On timeouts preserve the event ID. With a database interruption return 503 and retry. A stored Hold is a durable original receipt and requires investigation. No real processing occurs.

## Historical lab releases

Render Model Lab calls GET /api/model?amount=100&hour=12&category=grocery_pos.
This legacy endpoint is separate from ML checkout. Hosted examples go to the server and may
appear in logs. Use synthetic inputs only. The separate ZIP worker stays local.

Train with pandas 3.1.2 and scikit-learn 1.9.1 using
`python scripts/train_demo.py /private/archive.zip > /private/tree.json`.
Source is kartik2112/fraud-detection on Kaggle (CC0), archive SHA256
4e32829b9ba5a6b17af707c513c15204011044df0e8971e431cedca3d8c0a8a1.
In the dedicated Neon database create
`CREATE TABLE sparkov_models(version text PRIMARY KEY, payload jsonb NOT NULL)`
and insert version tree-1 with the JSON as a bound payload parameter.
The tree fitted all 1,296,675 train rows. On 555,719 separate test rows
ROC AUC was 0.9892 and average precision 0.7980 (0.386% fraud).
Scores reflect training leaf frequencies on synthetic data. They are
unsuitable for real payment decisions.

### Calibrated scoring upgrade

The [v2 reliability report](../reports/sparkov-reliability.md) compares the
calibrated booster with the original tree. The Render supervisor verifies the
private asset checksum and installs version `boosted-2` in Neon before serving
traffic. A mismatch fails startup rather than silently scoring with unrelated
weights. The installed database row is immutable. To roll back the model,
deploy the last working image without the v2 bundle configuration. Keep the
original `tree-1` row intact. These rows remain available in the historical lab.

### Optional LightGBM scorer

Use the historical Model Lab selector or append `&engine=lightgbm` to the example query.
The separate Neon row `boost-2` stores 110 LightGBM trees. Keep the calibrated
XGBoost row `boosted-2` intact. Reproduce the private payload with LightGBM
4.7.0 and the dependencies above using
`PYTHONPATH=src python scripts/train_lightgbm.py /private/archive.zip > /private/lightgbm.json`.
The trainer checks exported scores against native predictions every 101st test row.
The 0.50 cutoff is fixed. The model uses the full training split and derives a
nighttime flag from the hour. Scores have no separate calibration step.

### History model

The historical form starts with LightGBM + history. Existing callers without an engine parameter retain the previous default. For a synthetic example use
`GET /api/model?engine=history&amount=24.84&hour=22&category=health_fitness&minutes=1120&previous=21.69&recent=0&day=4&week=29&average=160.27&peak_day=1063.03&peak_week=1063.03`.
Use only synthetic aggregates. Query strings may be logged. No card ID is required.

Use the LightGBM environment above and run
`PYTHONPATH=src python scripts/train_history.py /private/archive.zip > /private/history.json`.
Insert the private JSON as a bound jsonb parameter in sparkov_models with version `history-3` before deploying. The server caches versions. Use a new version for new weights.

The trainer sorts by local time and groups by synthetic card. It excludes simultaneous and future purchases, uses elapsed whole minutes and last amount, counts for 6 hours, 24 hours and 7 days, mean amount for 7 days and maxima for 24 hours and 7 days. No prior payment gives -1 minutes and zero amounts and counts. Earlier test purchases contribute to later histories without their labels. Card IDs are excluded from scoring features.

The last 15% of the training period determined the F1 cutoff (0.510472). Validation F1 rose from 0.9392 to 0.9462 after adding the daily count and both maxima. After refitting on all 1,296,675 training payments, the model caught 1,907 fraud cases and raised 73 false alerts on 555,719 test payments. Average precision was 0.9666 and ROC AUC was 0.9991. Among payments under $50 it caught 364 frauds, missed 98 and raised 24 false alerts. The test period has been reused across experiments. The scores are uncalibrated and require fresh validation before any real use.
