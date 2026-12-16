# FraudShield AI

[![Launch live demo](https://img.shields.io/badge/Launch_live_demo-Render-087f72?style=for-the-badge)](https://fraudshield-demo-xp7b.onrender.com/)

**Live app** · https://fraudshield-demo-xp7b.onrender.com/

**[Open the live ML payment simulator](https://fraudshield-demo-xp7b.onrender.com/)** · [Compare models](https://fraudshield-demo-xp7b.onrender.com/#model) · [Learning notebook](notebooks/Learning.ipynb) · [100 interview questions](docs/INTERVIEW_PREPARATION.md)

Developed by **Aman Kumar · IIT Delhi** with Codex implementation assistance.

FraudShield is a synthetic credit card fraud detection and investigation platform. Submit a simulated payment, inspect the history behind its risk score and see how a verification or analyst review changes its status. It never processes payments. Use fictional inputs only. The free service may take time to wake up.

![Transaction overview from a seeded workspace](reports/overview.png)

## Try it in two minutes

1. In a fresh workspace select **Payment simulator**, Maya Chen and Blue Bottle. Set $700 and January 6, 2026 at 23:00 UTC. Submit the payment.
2. Inspect the estimated ensemble contributions in percentage points and simulate a failed check followed by a pass. No OTP or banking information is required. If the workspace already contains other purchases, the score can change.
3. Retry the last event ID and check the live feed. Open **Investigation centre**. Saving a review requires an analyst credential. Inspect **Model monitoring** for session-level measurements.
4. In **Model lab** compare model outputs for one payment and experiment with weights. The preview saves no payment. The historical models and private browser ZIP experiment are separate. [GitHub Pages](https://starav18.github.io/FraudShield/) runs a labelled local fixture for offline-style demonstrations.

[Verification screenshot](reports/verification.png) · [Comparison screenshot](reports/comparison.png) · [Test results](reports/final_test_report.md) · [Deployment verification](reports/deployment_verification.md)

## How a payment moves through the app

```mermaid
flowchart LR
UI[Next.js on Render] --> API[FastAPI]
API --> Session[Neon lock and replay check]
Session --> H[55 features]
H --> GB[LightGBM + XGBoost]
H --> Compare[Other learners and experimental blend]
Cal --> SHAP[Estimated probability contributions]
GB --> Cal[Platt calibration]
Cal --> Policy{Score}
Policy -->|below 5%| Approve
Policy -->|5% to under 75%| Review[Verification or held queue]
Policy -->|75% and up| Block
Approve --> DB[Neon PostgreSQL]
Review --> DB
Block --> DB
DB --> SSE[Live dashboard]
SSE --> Analyst[Analyst audit]
Analyst --> Offline[Quarantined feedback]
```

[Full architecture](docs/PROJECT_ARCHITECTURE.md) · [API and installation](deploy/README.md) · [Feature dictionary](reports/feature_dictionary.md) · [Data and ten EDA charts](reports/eda/README.md)

## What the numbers mean

**Sparkov-5** combines 87.5% LightGBM with 12.5% XGBoost and calibrates the result using Platt scaling. It checks for clusters of unusual payments over the preceding 24 and 72 hours. A payment cannot influence another payment in the same second.

|Historical Sparkov test • 555,719 rows|Precision|Recall|F1|False alerts|Missed fraud|
|---|---:|---:|---:|---:|---:|
|Previous v4 alerts at 3%|65.08%|95.06%|77.26%|1,094|106|
|**Live v5 alerts at 5%**|**84.48%**|**96.92%**|**90.27%**|**382**|**66**|
|v5 diagnostic cutoff at 37.40%|97.13%|94.64%|95.87%|60|115|
|v5 blocks alone at 75%|99.15%|92.21%|95.56%|17|167|

Alerts include verification and blocks. Of 382 legitimate alerts, 365 would enter review and 17 would be blocked. The daily verification limit is 20 per workspace. Excess cases stay pending. Unavailable inference holds the transaction when storage is healthy.

Average precision improved from 0.9518 to 0.9822 and Brier score fell from 0.000571 to 0.000258. The 1,296,675 training-period transactions include separate windows for fitting, blending, calibration and policy selection. The historical test period is synthetic and has been evaluated before. Performance on new customers and real payments remains unknown. Only 16 test transactions had no previous history.

[Release details](reports/reliability_v5.md) · [Validation](reports/validation.json) · [Model comparison](reports/model_comparison.md) · [Explanations](reports/shap.png) · [Manifest](reports/release.json)

## Reproduce and study

For a local fixture, copy .env.example to .env, set independent random DB_PASSWORD and ANALYST_KEY values, then run `docker compose up --build` and visit http://localhost:3100. The [ML setup and deployment guide](deploy/README.md) explains private artifacts, training, migrations, testing and rollback.

- [Learning guide](docs/LEARNING_GUIDE.md) · [Derivations](docs/MATHEMATICAL_DERIVATIONS.md) · [Three-hour revision](docs/QUICK_REVISION.md)
- [Debugging](docs/DEBUGGING_JOURNEY.md) · [Release checklist](reports/implementation_progress.md) · [Design decisions](reports/decisions_log.md)

Next steps include paired evaluation on a fresh time horizon, representative labels for approvals, identity-based analyst access, incremental feature storage, stronger rate limiting and a prospective cost comparison including the prior history model.
