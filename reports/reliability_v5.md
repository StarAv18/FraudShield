# Sparkov 5 reliability review

The [previous release](v4_release.json) and [current release](release.json) cover the same historical test period. The new policy caught 40 additional frauds, reduced legitimate alerts by 712 and reduced false blocks from 47 to 17. Both the model and decision thresholds changed. The comparison measures their combined impact.

[Rolling validation](context_trials.json) evaluates two LightGBM configurations. A frozen category, amount and time lookup uses the first 280,000 labels with ten pseudo-observations at the prefix prevalence. The new LightGBM fit excludes that prefix. Other learners use the original features. The selected blend lowered simulated selection cost from $7,671.95 to $5,498.28. The diagnostic cutoff maximizes policy-window F1. Checkout uses the cost policy.

[Monthly recall](slices.json) ranged from 95.64% to 97.74%. Food and dining recall was 83.33% and three of sixteen cold-start transactions were missed frauds. Collect more first-payment outcomes before trusting this slice. Historical labels and hand-built profiles cannot establish live financial performance.

For each of 556 sampled test rows the package builder checks that the reference score plus signed contributions recovers the final probability. Four paired permutation paths produce approximate contributions. Reference choice and correlated features affect attribution. The timing in the manifest covers raw scoring only. Checkout includes explanations, history and persistence.

The installer verifies the pinned checksum and stored envelope. An invalid model holds payments when storage is available. Keep the previous row for rollback.

## Selection tradeoffs

The updated standalone LightGBM achieved higher historical F1 (91.64%) and 72 fewer false alerts than the selected ensemble, with three additional misses. The selection window favored the ensemble on cost and the weighted objective. The exploratory equal blend excluding MLP showed a still lower simulated cost ($4,682.13), with weaker average precision and Brier score on the historical file. Equal-weight ablations were outside the prespecified candidate set. Review those alternatives on fresh data before changing the policy. [Full comparison](model_comparison.md) and [checkout timings](final_test_report.md).
