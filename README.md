# FraudShield AI

Developed by **Aman Kumar · IIT Delhi**

**[Launch live FraudShield demo → Model Lab](https://fraudshield-demo-xp7b.onrender.com/#model)** · [Training and deployment details](deploy/README.md#hosted-sparkov-scoring)

FraudShield is a full-stack fraud detection lab for synthetic card payments. Compare machine learning models, simulate checkout decisions, investigate flagged purchases and record analyst reviews. The Next.js interface calls FastAPI on Render and stores demo transactions, reviews and versioned models in Neon PostgreSQL.

## What changed when the model saw earlier purchases?

On 555,719 synthetic Sparkov test transactions, including 2,145 fraud cases, the history model detected **378 more frauds** with **275 fewer false alerts** than calibrated XGBoost. Each model uses its own cutoff.

| Model | Precision | Recall | Fraud caught under $50 | False alerts | Missed fraud |
|---|---:|---:|---:|---:|---:|
| Calibrated XGBoost | 81.46% | 71.28% | 160 / 462 | 348 | 616 |
| LightGBM | 83.68% | 69.56% | 157 / 462 | 291 | 653 |
| **LightGBM + history** | **96.31%** | **88.90%** | **364 / 462** | **73** | **238** |

Open the live Model Lab and press **Score example**. The $24.84 example follows a day with a $1,063.03 purchase. Switch models to compare how they flag the same payment. Checkout remains a separate rules simulation.

The history model uses additional inputs. Results on this reused synthetic benchmark cannot establish performance on real payments. [History model methodology](deploy/README.md#history-model) · [Earlier benchmark and calibration](reports/sparkov-reliability.md)

[Open Model Lab](https://starav18.github.io/FraudShield/#model) · [Public simulation](https://starav18.github.io/FraudShield/) · [Walkthrough](reports/walkthrough.mp4) · [Model card](reports/model-card.md) · [Reliability](reports/reliability.md) · [Learning notebook](notebooks/Learning.ipynb)

Simulate a USD purchase, inspect its risk factors, record a review and compare review budgets. The public Pages build runs entirely in the browser with local storage, simulated reviews and fixed **FIXTURE** rules. Never enter financial or personal data. Real-world performance is unknown. The local stack adds durable PostgreSQL records, analyst authentication and server-sent updates.

## Train and evaluate from one link

Open [Model Lab](https://starav18.github.io/FraudShield/#model) on a desktop browser and choose the Sparkov ZIP. The browser reads fraudTrain.csv first, selects a threshold using the latest 20% of training events, then scores fraudTest.csv. Download the JSON report before leaving. Check the approve-all accuracy, fraud recall, precision and average precision together. This browser experiment is separate from the hosted benchmark above.

| Area | What runs | Storage |
|---|---|---|
| [Dashboard and checkout](https://starav18.github.io/FraudShield/) | Fixed synthetic decisions and simulated reviews | Browser storage on Pages |
| Policy lab | Threshold and cost scenarios | In memory |
| [Model Lab](https://starav18.github.io/FraudShield/#model) | Private boosted-tree experiment | Browser memory, optional aggregate report |
| [Render and Neon setup](deploy/README.md) | Next.js and FastAPI with authenticated reviews | Dedicated PostgreSQL database |
| [Research pipeline](src/fraudshield/cli.py) | Offline model comparison and evaluation | Local ignored artifacts |

Model Lab expects unmodified, chronologically ordered Sparkov CSVs with single-line records. ZIP size limit 300 MiB, CSV size limit 650 MB each, maximum 1.5M training and 700k test rows. Use only trusted datasets. A worker discards the model after evaluation. Browser results do not change checkout scoring.

## Two-minute demo

1. Inspect Apple Store. The $949 purchase is labelled legitimate but flagged because the earlier $37 purchase makes the ratio large. Save a review explaining the false alarm.
2. Open Checkout in a second tab on the same origin. Send a $64.50 grocery purchase, close its receipt and retry the same ID. Verify one new feed row and refresh.
3. Submit a burst. Open the last receipt and inspect the prior five-minute count. Use Reset demo to switch to a fresh session with the six original events. Old sessions remain stored.
4. Open Policy lab and lower capacity to zero. Compare review workload, misses and simulated cost. Only the six labelled scenarios enter this calculation. Production settings never change.

## Local setup

Linux or Windows PowerShell with Docker Compose v2. Copy .env.example to .env using `cp .env.example .env` or `Copy-Item .env.example .env`. Set both fields to independent random hexadecimal strings (32 bytes each). Run `docker compose up --build`. Open port 3100 on localhost. Use ANALYST_KEY in the local review form. The API migrates the database before startup. Health checks live under /api/health/live and /api/health/ready. Stop with `docker compose down`. Preserve the named database volume. For rollback restore the previous compatible images and a tested database backup before replaying the six scenarios.

```mermaid
flowchart LR
Checkout --> Next --> FastAPI --> Lock[Session lock]
Lock --> History[Strictly earlier history] --> Rules --> Postgres
Postgres --> Stream[SSE revision] --> Dashboard
Dashboard --> Review[Authenticated review] --> Postgres
CSV[Private Sparkov files] --> Folds --> Blend --> Calibration --> Policy --> Holdout
```

### Development

Use Python 3.11, Node 24 and a local PostgreSQL 16 database. Create a virtual environment with `python -m venv .venv`. Activate with `source .venv/bin/activate` or `.venv\Scripts\Activate.ps1`. Export PYTHONPATH=src, DATABASE_URL (postgresql+psycopg driver URL) and ANALYST_KEY. PowerShell uses `$env:PYTHONPATH="src"` and the same syntax for other variables. Run from the repository root.

```sh
python -m pip install -r requirements.txt
alembic upgrade head
ruff check src scripts tests
pytest -q
uvicorn fraudshield.api:app --port 8100 --no-access-log
```

In another terminal with the same analyst key run `cd web`, `npm ci`, `npm run build`, `npm run check`, then `npm run dev`. From web run `node smoke.mjs http://localhost:3000` with CHROME set to the installed Chromium executable. For Pages build with PAGES=1 and NEXT_PUBLIC_STATIC=1 in the environment. Publish only web/out with an empty .nojekyll on gh-pages. Pages uses /FraudShield/ as its base path.

POST /transactions accepts an X-Session header with a random UUID. Treat it as a private demo capability. Reusing the body and session replays the receipt. Changed content with the same ID returns 409. GET /transactions supports q, action, offset and limit. The UI shows the most recent 500 server transactions. POST /reviews needs Authorization Bearer plus the analyst key. Send event_id, version (prior review count), outcome (Fraud or Legitimate), and note.

```json
{"event_id":"00000000-0000-4000-8000-000000000099","demo_card_id":"Maya Chen","event_time":"2026-01-05T17:00:00Z","amount_cents":6450,"merchant_id":"Green Basket"}
```

## Offline experiments

Install CPU dependencies in the same environment using `python -m pip install -r requirements-ml.txt --extra-index-url https://download.pytorch.org/whl/cpu`. Use only trusted local artifacts. Run `python -m fraudshield.cli doctor`, then replace doctor with ingest, features, train, calibrate, select and replay in order. Default fixture mode generates 4,000 rows for pipeline checks only. Its outputs stay in ignored artifacts/fixture. No model is served automatically.

For a full run first verify access and terms at [Kaggle](https://www.kaggle.com/datasets/kartik2112/fraud-detection). Put fraudTrain.csv and fraudTest.csv under data/raw/sparkov. Set DATA_TERMS and DATA_RETRIEVED to the verified terms and retrieval date. Append `--config full` to every command. Review reports/data_manifest.json, windows.json, experiments.csv and policy.json. Freeze the run, then run `python -m fraudshield.cli evaluate --config full` once for reports/evaluation.json and pr.csv. Keep raw data and artifacts private. The hosted tree uses a separate training script documented in deploy/README.md. See PROGRESS.md for release gaps.
