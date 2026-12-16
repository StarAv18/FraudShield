# Milestones
- [x] Sparkov 5 • past-payment context, calibrated ensemble, immutable Neon release and [timing checks](final_test_report.md)
- [x] Baseline registry, architecture and source audit
- [x] Shared features and data checks
- [x] Selection and validation
- [x] Checkout and UI
- [x] Verification and rollout

## Acceptance evidence
|Requested area|Status and evidence|
|---|---|
|Existing behavior and data|Prior model rows retained. New application replaces normal fixture checkout. Local fixture smoke and hosted playback passed. [Baseline](architecture_audit.md)|
|Sparkov and leakage|Both files, stable chronological replay, duplicate and tie checks. [EDA](eda/README.md). No untouched future sample available.|
|Training, selection, calibration|XGBoost, forest, MLP, LightGBM, logistic, blend and diagnostics in [comparison](model_comparison.md). Limited grid. Published validation includes all trials and calibration options.|
|Checkout, history and failure behavior|Shared library, model signature checks, deterministic replay, explicit holds. [Tests](final_test_report.md)|
|Dashboard, verification, overflow and audit|Real SSE feed, append-only events, attempt and analyst records, simulated verification and per-day capacity. [Live checks](deployment_verification.md)|
|Explanations and lab|SHAP reconstruction, raw scores, normalized experiment weights, historical curves, cost scenarios and browser experiment. The adjustable cost simulator uses the six labeled scenarios.|
|Monitoring and retraining|PSI for payment size, risk distribution, missing scores, review Brier, controller errors and release info. Label snapshots stay quarantined. No automatic training on biased feedback.|
|Notebook and interview preparation|Original 12 cells preserved, 30 chapters, runnable examples, 100 Q&A and role-specific pitches. [Guide](../docs/LEARNING_GUIDE.md)|
|GitHub, Render, Neon|Private payload installed with readback, existing service retained and Pages labeled. CI and browser tests passed. The final local 2,000-request rerun produced zero errors. All 39 notebook code cells ran.|

## Known limits
This is a portfolio simulation. The API uses anonymous session capabilities and shared analyst authorization. Simulated verification and review do not move money. Full external authentication, independent future labels, multi-region failover, continuous alerting and unbiased retraining require additional infrastructure or data. Failure injection covered local storage errors and retry behavior. A true regional outage and full production rollback have not been exercised. The offline search uses bounded configurations and an AP grid. The notebook is a study companion with runnable examples and linked evidence, not a full transcript of every experiment.
