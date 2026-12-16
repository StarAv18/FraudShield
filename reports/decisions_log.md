# Decisions
Use local synthetic clock components consistently. Never send card identifiers to a model. Sort stably, group by card, and query history before applying the entire timestamp batch. Reserve separate chronological windows for blending, calibration and costs. Keep private weights in Neon. Use explicit demo rules on Pages only.

## Release decisions
- The 30-day customer context is based on attempted purchases. This preserves burst signals. It also means simulated blocks can contribute to later features.
- LightGBM was the lowest-objective eligible learner. The equal blend and ablations are retained for review. Comparing additional blend objectives requires a fresh selection period.
- The optimized blend is available as a raw Model Lab comparison. The deployed endpoint routes on Platt-scaled LightGBM. Review and classification thresholds are documented separately.
- Numeric compressed JSON allows CPU scoring without native model dependencies in the web image. A digest in source binds the package. Registry rows are retained for rollback.
- We use a one-row interventional background so local tree explanations can run synchronously. They are raw margins. Changing background alters the explanation.
- Simulated pass/fail controls avoid collecting codes. Attempts expire after five minutes. Original receipts remain immutable, with verification and analyst state appended.
- CI uses explicit fixture mode with no private data. ML integration and real-browser checks run separately with the private release. Never populate CI with production connection strings.
