# FraudShield AI

**[Open the live ML payment simulator](https://fraudshield-demo-xp7b.onrender.com/)** · [Compare models](https://fraudshield-demo-xp7b.onrender.com/#model) · [Learning notebook](notebooks/Learning.ipynb) · [100 interview questions](docs/INTERVIEW_PREPARATION.md)

Developed by **Aman Kumar · IIT Delhi** with Codex implementation assistance.

FraudShield is a synthetic credit card fraud detection and investigation platform. Submit a simulated payment, inspect the history behind its risk score and see how a verification or analyst review changes its status. It never processes payments. Use fictional inputs only. The free service may take time to wake up.

![Transaction overview from a seeded workspace](reports/overview.png)

## Try it in two minutes

1. In a fresh workspace select **Payment simulator**, Maya Chen and Blue Bottle. Set $700 and January 6, 2026 at 23:00 UTC. Submit the payment.
2. Inspect the signed LightGBM contributions and simulate a failed check followed by a pass. No OTP or banking information is required. If the workspace already contains other purchases, the score can change.
3. Retry the last event ID and check the live feed. Open **Investigation centre**. Saving a review requires an analyst credential. Inspect **Model monitoring** for session-level measurements.
4. In **Model lab** compare model outputs for one payment and experiment with weights. The preview saves no payment. The historical models and private browser ZIP experiment are separate. [GitHub Pages](https://starav18.github.io/FraudShield/) runs a labelled local fixture for offline-style demonstrations.

[Verification screenshot](reports/verification.png) · [Comparison screenshot](reports/comparison.png) · [Test results](reports/final_test_report.md) · [Deployment verification](reports/deployment_verification.md)

## How a payment moves through the app

```mermaid
flowchart LR
UI[Next.js on Render] --> API[FastAPI]
API --> Session[Neon lock and replay check]
Session --> H[47 features]
H --> GB[LightGBM]
H --> Compare[Other learners and experimental blend]
GB --> SHAP[Margin explanation]
GB --> Cal[Platt calibration]
Cal --> Policy{Score}
Policy -->|below 3%| Approve
Policy -->|3% to under 65%| Review[Verification or held queue]
Policy -->|65% and up| Block
Approve --> DB[Neon PostgreSQL]
Review --> DB
Block --> DB
DB --> SSE[Live dashboard]
SSE --> Analyst[Analyst audit]
Analyst --> Offline[Quarantined feedback]
```

[Full architecture](docs/PROJECT_ARCHITECTURE.md) · [API and installation](deploy/README.md) · [Feature dictionary](reports/feature_dictionary.md) · [Data and ten EDA charts](reports/eda/README.md)

## What the numbers mean

The deployed model is **sparkov-4 • calibrated LightGBM**. Approval, verification and block use a cost-based policy. The earlier checkout used hand-written rules and had no comparable Sparkov benchmark. The earlier history model ran only in Model Lab.

|Historical Sparkov test • 555,719 rows|Precision|Recall|F1|False alerts|Missed fraud|
|---|---:|---:|---:|---:|---:|
|Earlier history-3 lab cutoff|96.31%|88.90%|92.46%|73|238|
|New diagnostic F1 cutoff of 31.63%|92.94%|88.34%|90.58%|144|250|
|**Live alert boundary of 3%**|**65.08%**|**95.06%**|**77.26%**|**1,094**|**106**|
|Block boundary alone at 65%|97.43%|83.08%|89.68%|47|363|

Alerts include verification. Of 1,094 legitimate alerts, 47 would have been blocked. The rest enter verification. Daily capacity is 20 per workspace. Excess cases remain pending. Unavailable inference holds the transaction when storage is healthy.

The new learner’s historical AP was 0.9518 and ROC AUC was 0.9986. Earlier history-3 had stronger AP (0.9666). The blend optimized for ranking uses XGBoost 50%, random forest 0%, PyTorch MLP 25% and LightGBM 25%. Its selection-window cost exceeded LightGBM’s. The previous history model and diagnostic equal-weight variants were outside the eligible selection set. See [comparison and ablations](reports/model_comparison.md), [validation](reports/validation.json), [SHAP](reports/shap.png) and [release manifest](reports/release.json).

The original Sparkov ZIP contains 1,296,675 training-period records and 555,719 historical test records. The new model fit uses the first 881,739, leaving later windows for blending, calibration, threshold tuning, selection and a reserve. Previous experiments already used the test period. No independent future data or real financial outcomes were available. Regional bias, short histories and delayed labels need prospective checks. Dollar estimates are simulations.

## Reproduce and study

For a local fixture, copy .env.example to .env, set independent random DB_PASSWORD and ANALYST_KEY values, then run `docker compose up --build` and visit http://localhost:3100. The [ML setup and deployment guide](deploy/README.md) explains private artifacts, training, migrations, testing and rollback.

- [Learning guide](docs/LEARNING_GUIDE.md) · [Derivations](docs/MATHEMATICAL_DERIVATIONS.md) · [Three-hour revision](docs/QUICK_REVISION.md)
- [Debugging](docs/DEBUGGING_JOURNEY.md) · [Release checklist](reports/implementation_progress.md) · [Design decisions](reports/decisions_log.md)

Next steps include paired evaluation on a fresh time horizon, representative labels for approvals, identity-based analyst access, incremental feature storage, stronger rate limiting and a prospective cost comparison including the prior history model.
