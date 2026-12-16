> Historical fixture report. See [current comparison](model_comparison.md) and [live deployment](deployment_verification.md).

# Rules v1 • teaching only

The earlier fixture release used deterministic rules. It cannot infer the probability of real fraud. It never moves money. The six examples are hand-picked to exercise decisions. A genuine $949 electronics purchase follows $37 of spending and is incorrectly flagged. The two scenario fraud labels were chosen for demonstration. Reviewer feedback does not change those labels.

## Features

Only strictly earlier events on the same demo card count. Amount is in dollars. Numeric inputs include log1p(amount), weekday, hour sine/cosine, Haversine km, prior 5-minute and 24-hour counts (inclusive lower bound), seconds since last payment (-1 for none), prior 30-day mean, amount/mean with a one-cent floor, missing-history and unseen-merchant flags. Category uses one-hot encoding. No identifiers or labels enter the feature matrix.

Fixture score = 0.025 + min(0.53, 0.043 × ratio) + min(0.52, 0.18 × five-minute count) + 0.31 for distance over 500 km + 0.08 for new merchant + 0.05 for missing history. Cap at 0.99. Cold mean is $50. Review at 0.40, simulate block at 0.80. After 20 reviews per UTC day, excess reviews approve and record overflow. Displayed scores use a 100-point scale.

## Experiment protocol

Offline only. Train on the first 60% of development events, blend on the next 15%, calibrate on 10%, choose policy on the remaining 15%. Ties stay together at window boundaries. The fitting window supplies fallback medians. Three expanding folds compare always-legitimate, logistic with and without history, random forests, histogram XGBoost and a PyTorch MLP. Separate runs change weights or sample negatives. Finalists repeat on three seeds, refitting with seed 7. Blend grid competes against logistic AP. Sigmoid calibration may hurt reliability. Compare policy Brier score, log loss and bin sizes before trusting any calibration. Review costs and capture assumptions are illustrative.

No authorized Sparkov run or validated bundle is included. Generated smoke data encodes artificial amount dependence. It is unsuitable for measuring fraud detection. Before promotion require independent labels, history parity, comparable recall, cost and false-positive checks, subgroup inspection, verified bundle integrity and reconstruction tests for explanations. Day resampling ignores serial dependence. Small subgroups can be unstable. Use a fresh future holdout for revisions. Track input drift, action mix, latency, and mature outcomes for all payments. Review-only labels are biased.

## Browser GBT v1

A separate browser-only experiment fits 52 Newton-boosted trees of depth up to six, learning rate 0.17, deterministic seed 73, with uniform row subsampling for large training sets. Quantized features include log amount, category, hour, approximate distance, previous-day count, recency, spending ratio and 30-day mean. Unknown categories use a reserved bin. History updates occur after each tied timestamp. A validation tail selects the highest F1 score cutoff before test scoring. Reported scores are uncalibrated. Average precision groups tied scores. No automatic promotion is performed. This differs from the offline ensemble described above.
