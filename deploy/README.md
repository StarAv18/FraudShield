# Hosted fixture demo: Render + Neon
The existing GitHub Pages build stays browser-only. The Render service runs the
Next.js and FastAPI demo together; only Next.js listens on Render's public port.
This is a synthetic-data sandbox using fixed scoring rules, not a trained model
or a payment processor. Never enter real customer or financial information.

1. Create a **dedicated** Neon PostgreSQL project or database for FraudShield,
   preferably in AWS Singapore for this Blueprint. Do not reuse application
   tables or a role with access to another project's data.
2. In Neon's connection dialog, select that database and turn **Connection pooling**
   off. Set the resulting direct URL only as Render's secret `DATABASE_URL`.
   Never paste it into an issue, commit, README, chat or shell history. The service
   normalizes the PostgreSQL driver and verifies the Neon TLS certificate.
3. Deploy the root Render Blueprint using the Free web service plan. It provisions
   no Render database. Render generates the independent server-side `ANALYST_KEY`;
   authorised demo operators can retrieve it from the Render dashboard to use the
   review form. Do not publish that key.
4. The service migrates the dedicated database at startup. Verify
   `/api/health/ready`, open the dashboard, submit one sample purchase, confirm
   it persists after reload, then verify review and policy sandbox using sample
   data. The health endpoint is not proof of those workflows on its own.
5. Add the live URL to the root README only after verification. The static Pages
   demo does not rely on this service and remains shareable during a cold start
   or outage. Render Free and Neon Free usage limits still apply.

## Model Lab deployment

The public [Pages experiment](https://starav18.github.io/FraudShield/#model) and the Render build include the same browser worker. On an existing Render service with manual deployment enabled, deploy the newest main commit and check /api/health/ready and /#model. The new feature sends no dataset or model to Neon and needs no schema change. Keep the existing dedicated DATABASE_URL and ANALYST_KEY bindings. The repository blueprint alone cannot establish the state of an existing deployment.

## Hosted Sparkov scoring

Render Model Lab calls GET /api/model?amount=100&hour=12&category=grocery_pos.
Only the checkout uses fixture rules. Hosted examples go to the server and may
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
original `tree-1` row intact. The simulation checkout still uses fixture rules.

### Optional LightGBM scorer

Use the Model Lab selector or append `&engine=lightgbm` to the example query.
The separate Neon row `boost-2` stores 110 LightGBM trees. Keep the calibrated
XGBoost row `boosted-2` intact. Reproduce the private payload with LightGBM
4.7.0 and the dependencies above using
`PYTHONPATH=src python scripts/train_lightgbm.py /private/archive.zip > /private/lightgbm.json`.
The trainer checks exported scores against native predictions every 101st test row.
The 0.50 cutoff is fixed. The model uses the full training split and derives a
nighttime flag from the hour. Scores have no separate calibration step.

### History model

The Render form starts with LightGBM + history. Existing callers without an engine parameter retain the previous default. For a synthetic example use
`GET /api/model?engine=history&amount=24.84&hour=22&category=health_fitness&minutes=1120&previous=21.69&recent=0&day=4&week=29&average=160.27&peak_day=1063.03&peak_week=1063.03`.
Use only synthetic aggregates. Query strings may be logged. No card ID is required.

Use the LightGBM environment above and run
`PYTHONPATH=src python scripts/train_history.py /private/archive.zip > /private/history.json`.
Insert the private JSON as a bound jsonb parameter in sparkov_models with version `history-3` before deploying. The server caches versions. Use a new version for new weights.

The trainer sorts by local time and groups by synthetic card. It excludes simultaneous and future purchases, uses elapsed whole minutes and last amount, counts for 6 hours, 24 hours and 7 days, mean amount for 7 days and maxima for 24 hours and 7 days. No prior payment gives -1 minutes and zero amounts and counts. Earlier test purchases contribute to later histories without their labels. Card IDs are excluded from scoring features.

The last 15% of the training period determined the F1 cutoff (0.510472). Validation F1 rose from 0.9392 to 0.9462 after adding the daily count and both maxima. After refitting on all 1,296,675 training payments, the model caught 1,907 fraud cases and raised 73 false alerts on 555,719 test payments. Average precision was 0.9666 and ROC AUC was 0.9991. Among payments under $50 it caught 364 frauds, missed 98 and raised 24 false alerts. The test period has been reused across experiments. The scores are uncalibrated and require fresh validation before any real use.
