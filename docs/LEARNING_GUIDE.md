# Learning guide

> **Release update** · Earlier examples cover Sparkov 4. [Sparkov 5](../reports/reliability_v5.md) combines LightGBM and XGBoost with 55 available features. Verification starts at 5% and blocking at 75%. Receipt explanations estimate changes in calibrated probability.


Start in [the notebook](../notebooks/Learning.ipynb) at Release lab. Earlier entries document prior versions. Run from the repository root or notebooks directory with Python 3.11. The small cells use the standard library.

01. [Problem understanding](../src/fraudshield/api.py) — Why is 99.8% accuracy misleading?

02. [Dataset and exploratory analysis](../scripts/prepare.py) — Why check both files together?

03. [Probability and statistics](../reports/eda/integrity.json) — Why can precision fall after launch?

04. [Class imbalance](../scripts/candidates.py) — Why undersample only in training?

05. [Feature engineering](../src/fraudshield/stream.py) — How do peaks help a small transaction?

06. [Data leakage](../src/fraudshield/stream.py) — How do equal timestamps work?

07. [Logistic regression](../scripts/candidates.py) — Why logistic regression?

08. [Decision trees](../src/fraudshield/release.py) — Why care about split equality?

09. [Random Forest](../scripts/candidates.py) — Why might a forest outperform boosting?

10. [Gradient boosting](../scripts/candidates.py) — What does the next tree learn?

11. [XGBoost derivation](../scripts/select_release.py) — Why select XGBoost for comparison?

12. [LightGBM](../reports/validation.json) — Why deploy LightGBM?

13. [Neural networks and backpropagation](../scripts/candidates.py) — Why try an MLP on tabular data?

14. [Loss functions](../scripts/candidates.py) — How does weighted BCE change decisions?

15. [Hyperparameter search](../reports/trials.json) — What was optimized?

16. [Weighted ensemble](../scripts/select_release.py) — How did you optimize ensemble weights?

17. [Probability calibration](../scripts/select_release.py) — Why calibrate after weighting?

18. [Evaluation metrics](../reports/comparison.json) — Why is R² unsuitable as the headline?

19. [Threshold optimization](../scripts/package_release.py) — Why are there three cutoff numbers?

20. [Financial cost](../scripts/select_release.py) — How do you price review?

21. [SHAP and explainability](../src/fraudshield/release.py) — What exactly do the explanations sum to?

22. [FastAPI and validation](../src/fraudshield/api.py) — What happens when scoring fails?

23. [PostgreSQL and concurrency](../migrations/versions/v3.py) — Why lock a session?

24. [Frontend architecture](../web/app/operations.tsx) — Why keep experimental controls local?

25. [Real-time communication](../web/app/page.tsx) — Why use SSE?

26. [Docker and deployment](../Dockerfile.render) — Why separate training from serving?

27. [Monitoring and MLOps](../src/fraudshield/api.py) — What if fraud patterns change?

28. [System design and scaling](../reports/ml_load.json) — Can you handle a million transactions daily?

29. [Testing and debugging](../tests/test_release.py) — Why verify native and exported scores?

30. [Interview defense](../README.md) — What was your individual contribution?

## How to check an interview claim

Use the [runbook](../deploy/README.md) for environment setup. From the repository root run the notebook in order. Follow [the feature map](../reports/feature_dictionary.md), [derivations](MATHEMATICAL_DERIVATIONS.md), [model comparison](../reports/model_comparison.md), [debug notes](DEBUGGING_JOURNEY.md) and [three-hour plan](QUICK_REVISION.md). Practice the [100 questions](INTERVIEW_PREPARATION.md) without reading answers first. When quoting a number, state the model version, period, denominator, threshold and whether the result was measured or estimated.

## Resume bullets to adapt after personally reviewing the work
- Built a synthetic fraud simulator with Codex assistance using FastAPI, Next.js, PostgreSQL and calibrated LightGBM, with idempotent payment replay, investigation receipts and a verification queue.
- Evaluated 555,719 historical synthetic transactions after chronological model development. Measured 95.06% recall at 65.08% alert precision, with 47 false blocks.
- Verified native-to-portable prediction parity and single-reference SHAP reconstruction. Ran 2,000 local requests without errors and browser checks on ten desktop and mobile views.
