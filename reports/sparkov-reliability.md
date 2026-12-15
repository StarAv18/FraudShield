# Sparkov v2: precision and reliability

This update compares the original hosted decision tree with a calibrated XGBoost model on the **same 555,719 simulated transactions** from the [CC0 Sparkov benchmark](https://www.kaggle.com/datasets/kartik2112/fraud-detection). The test period was not used to fit the reported model or select its cutoff, but it is a reused benchmark, not a fresh acceptance set. Results do not establish reliability on real transactions.

| Metric | Original tree | Calibrated XGBoost |
|---|---:|---:|
| Accuracy | 99.803% | 99.827% |
| Precision | 77.61% | 81.46% |
| Fraud recall | 68.86% | 71.28% |
| Average precision | 0.7980 | 0.8070 |
| ROC AUC | 0.9892 | 0.9949 |
| R² on predicted probabilities | 0.6126 | 0.6362 |
| Brier loss (lower is better) | 0.0014894 | 0.0013987 |
| Correct fraud flags | 1,477 | 1,529 |
| False alerts | 426 | 348 |
| Missed fraud | 668 | 616 |
| Alert cutoff | 0.5000 | 0.4286 |

The booster uses amount, local hour, category and fractional cents derived from the amount. The 1,296,675 training-period transactions were split chronologically into model fitting (66%), model selection (12%), probability calibration (11%) and cutoff selection (11%). The chosen cutoff maximized precision with at least 73% recall on the cutoff-selection period. No card numbers, names, addresses or merchant identifiers go into the serving model. Fraud prevalence was 0.386%; approving everything gives 99.61% accuracy and zero fraud recall.

The model bundle is checksummed, private, and versioned in Neon. Input validation, immutable database installation and scoring parity are covered by tests. Checkout remains a separate rules-based simulation. R² here is a descriptive squared-error statistic on binary probabilities, not the primary classification metric.

A paired day-level bootstrap on the reused benchmark gave a 95% interval of **+2.14 to +5.00 percentage points for precision** and **+1.63 to +3.99 points for recall**. Average precision improved in four of seven test months, not all seven. This quantifies variation within Sparkov only; an unseen dataset or future period is still needed before broader claims.

## Reproduce privately

With Python 3.12, use pandas 3.1.2, NumPy 2.5.5, scikit-learn 1.9.1 and xgboost-cpu 3.4.1.

```sh
python scripts/train_reliable.py /private/archive.zip /private/new-run
PYTHONPATH=src python scripts/export_reliable.py /private/new-run
```

The old tree remains in Neon and is usable without the v2 bundle configuration. Never add raw records, a private bundle, or credentials to GitHub.
