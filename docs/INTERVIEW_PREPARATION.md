# Interview preparation • 100 questions

> **Release update** · Earlier examples cover Sparkov 4. [Sparkov 5](../reports/reliability_v5.md) combines LightGBM and XGBoost with 55 available features. Verification starts at 5% and blocking at 75%. Receipt explanations estimate changes in calibrated probability.


Use the [speaking notes](#speaking-notes) after practicing the trace. Verify any first-person claim before using it.

## Chapter 01 • Problem understanding

[Evidence](../src/fraudshield/api.py)

**1. Why is 99.8% accuracy misleading?**

Approving everything gets 553574/555719 = 99.614% and catches zero fraud. Compare recall with false alerts and dollars missed before choosing a policy.

**2. What is the target?**

The label belongs to one attempted synthetic purchase. An analyst opinion, simulated verification result and model decision are separate observations.

**3. Why distinguish an attempt from a settled sale?**

Even a blocked attempt can signal a burst. History includes attempted payments. Dollar exposure therefore describes potential risk, and settlement data would be necessary to estimate actual losses.

## Chapter 02 • Dataset and exploratory analysis

[Evidence](../scripts/prepare.py)

**4. Why check both files together?**

A unique transaction inside each file could occur once in both. Concatenation followed by trans_num uniqueness catches that leakage while allowing returning cards.

**5. Why inspect time before sorting?**

Sorting hides anomalies. One training inversion appeared before stable sorting, so we recorded it and checked the boundary before replay.

**6. Could the same customer appear in training and test?**

Yes. The objective is future attempts on a returning population. A group-disjoint cohort would answer a different, useful question about new cards.

## Chapter 03 • Probability and statistics

[Evidence](../reports/eda/integrity.json)

**7. Why can precision fall after launch?**

At fixed sensitivity and false positive rate the numerator scales with prevalence. Fraud fell from 0.579% to 0.386%, so the same detector can have a smaller fraction of true alerts.

**8. How do we express uncertainty?**

Resample contiguous calendar blocks to keep bursts together. Seven days preserve a weekly cycle but cannot guarantee independence across blocks.

**9. What is the effective sample size?**

555,719 events are correlated by card and time. There are only 2,145 positives. Confidence intervals treating every attempt as independent may be too narrow.

## Chapter 04 • Class imbalance

[Evidence](../scripts/candidates.py)

**10. Why undersample only in training?**

The grid keeps fraud and samples 12% of negatives for speed. Validation must reflect operational prevalence or measured precision and calibration shift.

**11. Why avoid SMOTE here?**

Averaging different histories could imply an impossible sequence or fractional merchant flags. Real sampled training records preserve joint constraints.

**12. Why avoid optimizing accuracy?**

An extremely conservative classifier can classify nearly all negatives correctly. F1 and dollar cost give rare positives influence while preserving the price of false alarms.

## Chapter 05 • Feature engineering

[Evidence](../src/fraudshield/stream.py)

**13. How do peaks help a small transaction?**

A small purchase after an unusually large one may belong to a fraud burst. peak24 summarizes prior attempts and can interact with current amount and hour.

**14. What happens on first use?**

With no 30-day history the mean defaults to $50, deviation to zero and cold to one. An explicit indicator distinguishes this from an observed $50 mean.

**15. How are zero variances handled?**

The denominator is floored at one dollar, so constant histories produce finite deviations. This scale choice dampens sensitivity on very small purchases.

## Chapter 06 • Data leakage

[Evidence](../src/fraudshield/stream.py)

**16. How do equal timestamps work?**

The pending list buffers all rows at one second. Query sees only the last completed timestamp. A second payment at that exact second cannot use the first.

**17. Can earlier test rows influence later ones?**

Yes, payment information was available then. Future transactions, labels and review outcomes never enter replay. This tests a returning-customer stream.

**18. Can a known fraud label alter its own score?**

The label is popped before feature computation. Review fields never enter replay. Future training should use a maturity cutoff and an independently vetted label source.

## Chapter 07 • Logistic regression

[Evidence](../scripts/candidates.py)

**19. Why logistic regression?**

A linear log-odds baseline measures how far additive effects go. Signed log compression and training-only scaling keep extreme values manageable.

**20. How does a coefficient affect odds?**

A unit change in a standardized feature multiplies odds by exp(beta) holding the rest fixed. Interactions would need explicit columns.

**21. How do you scale negative feature values?**

Signed log1p preserves sign while compressing extremes. Mean and standard deviation learned from the fit rows are carried with the portable model.

## Chapter 08 • Decision trees

[Evidence](../src/fraudshield/release.py)

**22. Why care about split equality?**

XGBoost goes left on strict less-than. LightGBM numeric splits include equality. Using one comparison for both changes predictions exactly at boundaries.

**23. What causes overfitting in leaves?**

A rare category and a high dollar amount may isolate one positive. Minimum leaf constraints reduce unstable splits at the cost of missing small segments.

**24. What if one category is unseen?**

The public API rejects unknown merchants before inference. Offline preparation asserts the expected vocabulary. Adding a merchant category requires schema review and retraining.

## Chapter 09 • Random Forest

[Evidence](../scripts/candidates.py)

**25. Why might a forest outperform boosting?**

Averaging decorrelated trees reduces variance when labels are noisy. The portfolio forest had lower historical AP than boosting, so that argument alone did not justify deployment.

**26. Why did the forest get zero weight?**

The nonnegative simplex permits a vertex or face. At the tested resolution the best blending AP gained no improvement from a forest share. Other windows could disagree.

**27. Why bound forest leaves?**

A forest with many leaves expands the JSON payload and serving memory. The 180-leaf cap constrains export size and limits tiny regions.

## Chapter 10 • Gradient boosting

[Evidence](../scripts/candidates.py)

**28. What does the next tree learn?**

It follows the negative gradient of the objective. With binary log loss a fraud at p=.2 contributes a positive residual of .8 in margin space.

**29. Why couple depth with shrinkage?**

A deeper tree fits more interactions. Smaller steps and stopping checks limit memorization. Our paired grid cannot isolate each parameter effect.

**30. Can log amount improve a tree?**

It preserves order in exact arithmetic, so an exact split could already express the same distinction. Histogram binning, floating precision and column sampling can still change fits.

## Chapter 11 • XGBoost derivation

[Evidence](../scripts/select_release.py)

**31. Why select XGBoost for comparison?**

Regularized second-order updates suit nonlinear tabular interactions. Its ranking was competitive, but selection also charged for mistakes, reliability and serving cost.

**32. Derive the leaf update.**

For local objective Gw + (H+lambda)w²/2, derivative G+(H+lambda)w vanishes at -G/(H+lambda). L1 shrinks the numerator by soft thresholding.

**33. How is split gain derived?**

Minimizing each leaf quadratic yields minus G² divided by twice regularized curvature. Parent loss minus both child losses gives gain before the split penalty.

## Chapter 12 • LightGBM

[Evidence](../reports/validation.json)

**34. Why deploy LightGBM?**

Its selection-window cost was about $7,672 versus $9,366 for the AP-optimized blend. Its small numeric trees also support exact margin attribution with a fixed background.

**35. Where could the comparison be unfair?**

Ablations and equal blending used different optimized policies. Some diagnostic variants had lower cost. The winner is conditional on a predefined eligible set and objective.

**36. Does LightGBM always beat XGBoost?**

No. XGBoost had higher historical ranking AP in this run. We chose an operational objective in a separate period and should repeat it as costs change.

## Chapter 13 • Neural networks and backpropagation

[Evidence](../scripts/candidates.py)

**37. Why try an MLP on tabular data?**

It offers a smooth interaction learner with different errors. Its individual ranking lagged the trees, yet it received a quarter of the optimized weight.

**38. How does backprop reach the hidden layer?**

Multiply output error by the transpose of the next layer and the ReLU mask. An inactive unit contributes no local gradient. Evaluation disables dropout.

**39. What does dropout do at inference?**

It is disabled after training. Export includes affine matrices with ReLU between layers. Random dropout at serving would break repeatability and native parity.

## Chapter 14 • Loss functions

[Evidence](../scripts/candidates.py)

**40. How does weighted BCE change decisions?**

A positive loss multiplier increases the positive gradient magnitude. It changes the effective class prior, which is why calibration uses naturally distributed later rows.

**41. Why use log loss as well as Brier?**

Log loss penalizes confident failures sharply. Brier squares probability errors and is bounded. Both should be checked when positives are scarce.

**42. Why avoid hard labels for calibration?**

A yes/no outcome destroys ordering within each class. A calibrator needs continuous scores to learn differences between low and high confidence.

## Chapter 15 • Hyperparameter search

[Evidence](../reports/trials.json)

**43. What was optimized?**

Two deterministic configurations per family ran on two expanding folds. Mean validation AP chose the configuration. Final rounds were derived from training-side stopping checks.

**44. What did early stopping protect?**

The last section of each fit subset provided an internal stopping set. The next chronological fold measured ranking. A small search still has high selection variance.

**45. Was this a global hyperparameter search?**

No. Two configurations per learner give a reproducible bounded search. The selected index could change with additional folds, alternative loss functions or wider parameter ranges.

## Chapter 16 • Weighted ensemble

[Evidence](../scripts/select_release.py)

**46. How did you optimize ensemble weights?**

Search all nonnegative eighth-unit quadruples summing to one using blending AP. The order is XGBoost, forest, MLP and LightGBM. The result was .50, 0, .25, .25.

**47. What proves the ensemble helps?**

Its retrospective AP of .9580 exceeds equal blending at .9524. This is modest, reused evidence. Selection cost still favored the single learner over that optimized blend.

**48. Why no stacker?**

A fitted meta-model introduces variance and another validation decision. The simple convex blend can be audited and uses only four inputs. Stacking remains an experiment.

## Chapter 17 • Probability calibration

[Evidence](../scripts/select_release.py)

**49. Why calibrate after weighting?**

A weighted average need not retain calibrated probabilities. Fit Platt on clipped logits or monotone isotonic on a separate window, then compare later Brier scores.

**50. Why can isotonic hurt ranking?**

It pools adjacent scores into steps. Ties change average precision and sparse tails can take extreme values. Platt was chosen for LightGBM.

**51. Does ECE prove perfect reliability?**

Ten bins can mask local errors in the rare tail. Inspect observed counts and high-score bins alongside Brier and log loss before using estimated dollar exposure.

## Chapter 18 • Evaluation metrics

[Evidence](../reports/comparison.json)

**52. Why is R² unsuitable as the headline?**

The target is Bernoulli and the decision cost is asymmetric. R² obscures the ranking, operating threshold and errors on scarce positives. Report AP, calibration and counts.

**53. What does F2 emphasize?**

Recall gets four times the squared weighting in the harmonic trade-off. At 2039 TP, 1094 FP and 106 FN, F2 exceeds F1 because recall exceeds precision.

**54. How many alerts were false per thousand legitimate payments?**

Divide 1094 by 553574 and multiply by 1000, about 1.98. The much larger fraction of false alerts among alarms reflects the rarity of fraud.

## Chapter 19 • Threshold optimization

[Evidence](../scripts/package_release.py)

**55. Why are there three cutoff numbers?**

0.03 begins verification and 0.65 begins blocking. The separate 0.316319 diagnostic maximizes policy-window F1 and does not route payments.

**56. How reduce false positives without losing recall?**

Improve ranking with verified history or second-stage evidence. Compare candidate thresholds at matched recall on later data. Raising a cutoff alone generally trades away recall.

**57. How would you detect a threshold regression?**

Test exactly at both cutoffs and immediately below them. Then replay labeled slices and compare counts and costs at fixed prevalence and the proposed policy.

## Chapter 20 • Financial cost

[Evidence](../scripts/select_release.py)

**58. How do you price review?**

The simulation charges $12 per verification including labor and friction, 10% residual fraud, $150 per legitimate block and an extra $30 per over-capacity hold. These assumptions need sensitivity analysis.

**59. Why hold overflow?**

Review saturation is an operational constraint. Auto-approval lets queue load determine risk acceptance. A held transaction remains observable and available for manual work.

**60. What happens if review effectiveness drops?**

More fraud passes verification and the review term rises. Rerun the grid with a lower catch assumption before changing a live threshold.

## Chapter 21 • SHAP and explainability

[Evidence](../src/fraudshield/release.py)

**61. What exactly do the explanations sum to?**

The reference margin plus all signed contributions reconstructs the uncalibrated LightGBM margin. The sigmoid and calibrator then change units. Adding probability percentages would be wrong.

**62. Is this causal?**

No. One fixed reference defines the comparison. Correlated inputs can create unrealistic hybrids. Compare multiple references before making a robust interpretation.

**63. Why does background choice matter?**

A different reference changes which feature substitutions are necessary to reach each leaf. The same prediction can have different valid explanations depending on the comparison.

## Chapter 22 • FastAPI and validation

[Evidence](../src/fraudshield/api.py)

**64. What happens when scoring fails?**

A valid request with a functioning database receives a stored Hold with no score. Readiness fails on an invalid release. A database outage gives a retryable response when storage is impossible.

**65. Why integer cents?**

Exact integer comparison prevents accidental float mismatches on retries. The model sees dollars only after validation and cents conversion.

**66. How do you distinguish invalid input from downtime?**

Bad amounts or merchants produce 422. A conflicting event ID gives 409. Database errors are retryable 503 responses, and a stored unavailable score is an explicit hold.

## Chapter 23 • PostgreSQL and concurrency

[Evidence](../migrations/versions/v3.py)

**67. Why lock a session?**

Two requests could otherwise read the same history. Row locking serializes the session and the compound key makes the event unique. Other sessions can proceed.

**68. What is immutable?**

Original events, verification attempts and analyst reviews have update/delete guards. Revisions are mutable notifications. Database owners still need external tamper-evident controls.

**69. Why use a composite primary key?**

The session scopes a synthetic workspace. Two sessions may reuse an event UUID without revealing each other's receipts. Every query must still enforce session scoping.

## Chapter 24 • Frontend architecture

[Evidence](../web/app/operations.tsx)

**70. Why keep experimental controls local?**

A user can change blend weights without modifying checkout state. The panel recomputes a raw normalized average and labels calibrated deployed output separately.

**71. How do you prevent stale preview results?**

The comparison form clears the previous result when inputs change. The API recomputes history for a submitted synthetic clock. A subsequent purchase can change a future preview.

**72. How do you verify mobile UX?**

Playwright visits all ten tabs at 390 CSS pixels and checks document width. Also inspect screenshots, keyboard focus and long IDs because overflow tests alone miss clipping.

## Chapter 25 • Real-time communication

[Evidence](../web/app/page.tsx)

**73. Why use SSE?**

The server sends one-way revision notifications. Ordinary HTTP handles payments and reviews. A revision triggers a fresh read, making reconnect behavior simpler.

**74. What if a notification is lost?**

Polling every ten seconds provides eventual refresh. An interrupted client should retry a payment with the original event ID instead of assuming failure.

**75. Why might the event stream struggle at scale?**

Each open stream polls the database. Many clients create repeated reads and synchronous calls can stall the event loop. A fan-out broker would reduce this load.

## Chapter 26 • Docker and deployment

[Evidence](../Dockerfile.render)

**76. Why separate training from serving?**

Training needs PyTorch and native boosting libraries. The app reads a pinned numeric JSON export and uses Python inference, reducing image size and deployment requirements.

**77. How do you roll back?**

Retain previous model rows, pin and code. Ship a rollback build compatible with the current additive schema. An older migration runner may not recognize v3.

**78. How do you detect a corrupted artifact?**

The app verifies a pinned SHA-256 digest of compressed bytes before decompressing JSON and checks schema and version. A compromised deployment pipeline still requires independent signing controls.

## Chapter 27 • Monitoring and MLOps

[Evidence](../src/fraudshield/api.py)

**79. What if fraud patterns change?**

Track amount PSI, score mix and latency. Seek representative delayed labels and re-evaluate ranking, cost and calibration. Never promote solely because of drift.

**80. Why distrust reviewed Brier?**

Analysts prioritize suspicious transactions. Errors on approved cases are under-observed. Random audit sampling or externally verified outcomes are needed for unbiased estimates.

**81. Should drift trigger retraining immediately?**

No. Small synthetic sessions and seasonality inflate PSI. Verify data quality and delayed-label performance over an adequate period before training a candidate offline.

## Chapter 28 • System design and scaling

[Evidence](../reports/ml_load.json)

**82. Can you handle a million transactions daily?**

The average is 11.57 per second. Local throughput exceeded that for small sessions. Peak load, database latency and long histories make this insufficient evidence for a capacity guarantee.

**83. What changes at scale?**

Partition by account, persist incremental state with event-time ordering and publish via a transactional outbox. Benchmark tail latency with realistic skew and failure injection.

**84. What is the worst replay bottleneck?**

The session loads card history and replays it under a lock. Runtime grows with history and scanning each rolling peak. Incremental keyed state and monotone queues would limit this growth.

## Chapter 29 • Testing and debugging

[Evidence](../tests/test_release.py)

**85. Why verify native and exported scores?**

A boundary comparator or dtype change can silently redirect a tree. The exporter compares sampled scores and rejects excessive disagreement. Boundary fixtures complement sampling.

**86. What failed in the UI?**

A broad file-upload selector hid numeric fields. Isolating the hosted form and checking computed opacity captured a bug that programmatic filling alone missed.

**87. How would you test a race between analysts?**

Send two reviews with the same prior version under one session. The lock lets one append and the second observes a version mismatch. Confirm exactly one new row.

## Chapter 30 • Interview defense

[Evidence](../README.md)

**88. What was your individual contribution?**

Describe only decisions you personally made, requirements you provided, results you independently reproduced and trade-offs you can defend. Attribute implementation and testing assistance to Codex.

**89. How did you use AI coding tools?**

Codex wrote code and ran experiments. I would demonstrate a trace, derive a threshold and reproduce a test before claiming personal understanding. I would disclose the reused benchmark and the scope of automation.

**90. Why should we trust synthetic results?**

Trust them as reproducible evidence for the code and the stated simulated distribution. Real fraud evolves differently. Only an independently labeled future population can support operational performance claims.

## Research and production challenges

**91. How would you deploy in a real bank?**

Start in shadow mode with a signed artifact, access controls, encrypted identifiers, representative labels, independent risk review and an incident rollback plan. Require compliance and fairness review before customer impact.

**92. How do you test geographic bias?**

Compare performance and calibration across sufficiently populated regions. Location can proxy sensitive traits even when direct identifiers are removed. Include a location-free challenger.

**93. What would falsify the history hypothesis?**

A paired future replay where a no-history model achieves comparable cost and recall with narrower latency would weaken it. The present ablation also changes hyperparameters.

**94. How would you pitch this to an investigator?**

Show the attempted amount, earlier spending pattern and specific model factors. Ask for a decision with evidence. A risk score alone cannot establish intent.

**95. Why do model sizes differ from resident memory?**

JSON byte counts measure serialization. Python object overhead, cached prior models, server workers and runtime libraries add resident memory. Measure both under load.

**96. What happens to the 21st review?**

The event remains under review with an overflow flag and no self-verification. It stays in the analyst queue. The cap applies per workspace UTC day.

**97. How do you protect against reviewer bias?**

Keep feedback in a separate quarantine, exclude fixture labels and incomplete decisions, and collect independent random audits. Reviewed-only performance is conditional on the previous policy.

**98. What would you change after a regional outage?**

Provide durable idempotency across failover, reconciliation and a held queue. Test backup restoration and availability in staging before relying on a secondary region.

**99. What is the hardest production risk?**

A technically healthy API can make poorly calibrated decisions when prevalence changes. Monitor alerts and label quality as carefully as errors and latency.

**100. Which result would you avoid putting on a resume?**

Avoid claiming prevented bank losses, real-world accuracy or independently validated performance. State the synthetic population, threshold, evaluation period and engineering work that can be demonstrated.

## Speaking notes

### 30 seconds
FraudShield simulates what happens after a customer clicks Pay. It uses earlier spending, timing and location to estimate risk. Small risks pass, uncertain purchases enter verification and high risks are blocked in the simulation. I can show how the same transaction moves through the API, model and analyst screen, and explain why accuracy alone hides most of the problem.

### 60 seconds
Only about four in a thousand payments in the synthetic test period were fraudulent. A system that approved everything would score 99.61% accuracy. That led us to compare recall, precision and the dollar value of missed fraud. The checkout uses calibrated LightGBM, with other models available for comparison. At a diagnostic F1 threshold the model achieved 92.94% precision and 88.34% recall. The live policy deliberately opens verification earlier, catching 95.06% of simulated frauds with a lower 65.08% alert precision. An uncertain payment stays on hold if review capacity is exhausted. I would next evaluate on genuinely new data and test the assumed cost of verification.

### Two minutes
Start with the one-minute explanation. Then open Payment simulator. Choose Maya Chen, Blue Bottle, $700 and 23:00 UTC on January 6, 2026 in a fresh seeded session. Show the previous transactions and submit. The API validates the event and locks the session. A duplicate event returns the original receipt. A new transaction gets features derived from strictly earlier attempts. The receipt shows signed SHAP contributions in raw margin units, followed by the calibrated decision. Simulate a failed check followed by a successful one. The immutable decision stays Review while the verification trail records the outcome. Open Model lab and compare the same amount at the same simulated time. Explain why an AP-optimized blend can lose on business cost and why the comparison-only slider does not change checkout. End by explaining that these are synthetic scenarios and that changes in real customer behavior could invalidate the result.

### Five-minute technical walkthrough
1. **0–1 minute.** Use the 60-second explanation. Show the training and test boundary and ask the interviewer how many missed frauds they would tolerate.
2. **1–2.** Draw the seven rolling queues. Walk through the tie example in the notebook and derive the $60 z-score. Identify cold-start defaults and the difference between attempted and settled payments.
3. **2–3.** Draw the chronological fit, blending, calibration, policy and selection windows. Explain how 165 weight candidates yielded 50/0/25/25 and why the forest remains in comparison. Explain the difference between model rank and probability. Show the single-reference SHAP waterfall.
4. **3–4.** Submit the live example. Show the event ID, challenge, elapsed time and receipt. Replay the ID and inspect the feed. Explain what the database lock protects and what would happen if the model disappeared.
5. **4–5.** Open monitoring and discuss small samples, reviewed-only bias and release integrity. Finish with the test report, the weaker precision at the deployed alert threshold, the missing independent future dataset and how to stage a shadow trial.

### Audience-specific openings
- **HR.** The project connects a prediction to a decision a person can investigate. A key lesson was recognizing that a full review queue must lead to a hold. The code and experiments were developed with Codex assistance.
- **ML engineering.** I would start with training-serving parity, versioned JSON inference, temporal leakage, calibration and recovery from corrupt model artifacts. Ask me to trace the exact path from an event UUID to a receipt.
- **Data science.** I would compare the confusion matrices at verification and blocking thresholds. I would then test the sensitivity of the business decision to false-block cost and compare performance across calendar periods.
- **Research.** My hypothesis is that strictly earlier behavior improves ranking. The no-history result supports further testing, but hyperparameters differ. A future paired ablation with identical search budgets and an untouched time horizon would make a stronger case.
