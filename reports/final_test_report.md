# Release acceptance • sparkov-5

26 backend tests passed locally including the private release and exact agreement between batched tree path scores and independent scoring at 560 permutation steps. Public CI omits the two private integration tests. The Starlette TestClient deprecation warning remains. Recomputed sampled importance matched the packaged values within 1e-12 on 556 historical rows.

## Local checkout latency

Single Uvicorn process, local PostgreSQL, 100 synthetic sessions, 20 warmups per run and 1,000 measured requests per row. Repeated same-second transactions exclude history growth from the feature calculation. All new runs had zero HTTP or missing-score errors. Host contention varies. These numbers exclude Render wake-up and external database latency.

|Version|Concurrency|p50 ms|p95 ms|p99 ms|Requests/s|
|---|---:|---:|---:|---:|---:|
|[v4](ml_load.json)|1|6.63|9.94|12.44|139.0|
|[v5 initial](v5_initial_load.json)|1|40.74|51.64|84.60|23.3|
|[v5 optimized](v5_load.json)|1|13.76|20.81|33.28|65.6|
|v4|10|59.01|93.48|112.40|162.1|
|v5 initial|10|448.09|625.23|712.61|22.2|
|v5 optimized|10|141.00|212.54|239.22|68.3|

The optimized explainer evaluates feature substitutions together in each tree. At concurrency one, median latency fell by 66% compared with the initial blend. Checkout still takes longer than v4. The [deployment record](deployment_verification.md) covers live functionality.

---

# Release acceptance • sparkov-4
## Local
- PostgreSQL 16, Python 3.11. 24 pytest cases passed including the private artifact integration. CI omits that case unless the private artifact is supplied. Tests cover edge thresholds, schema/version/weight corruption, clock ties, unknown inputs, replay, concurrent copies, mocked database interruption, feature parity, explanation reconstruction, challenge retries, expiry and full queues. A Starlette TestClient deprecation warning remains.
- Native versus portable prediction checks at every 5,000th post-fit row. Max differences were 3.29e-8 XGBoost, 2.22e-16 forest, 2.61e-6 MLP, zero LightGBM and 2.22e-7 logistic. See comparison.json. The serving path does not import training libraries.
- [Controlled local HTTP results](ml_load.json) from scripts/load.py, 20 warmups per run, single Uvicorn process, 100 isolated sessions, repeated timestamps. At concurrency 1 p50/p95/p99 were 6.63/9.94/12.44 ms and throughput 139.0 requests/s. At 10 they were 59.01/93.48/112.40 ms and 162.1 requests/s. Both runs recorded 0 errors in 1,000 requests each. Server process high-water RSS observed after testing was 74,544 KiB. Process launch through first successful local readiness including model load took 797 ms. This excludes container startup and public cold wake. This rerun includes v3 audit triggers. No public load testing.
- Playwright passed submit, authenticated review, replay, reload, mobile, policy controls, three-state previews, a failed then successful simulated check, private ZIP processing, overlapping split rejection and ten-tab width checks. The full Kaggle ZIP completed on the local Pages build. The separate in-browser experiment returned 1,747 TP, 432 FP, 398 FN, 553,142 TN, AP .88498. The first browser attempt against local Next.js ran before readiness and was rerun after startup.

## Deployment
Use [the deployment record](deployment_verification.md). No real money, SMS, bank integrations, actual consumer data, independent prospective performance, regional failover, or sustained production traffic were tested. Browser automation on public URLs used a local proxy certificate exception. The separate API checks used normal TLS verification. The browser tests used synthetic data. No credentials are logged.

## Learning material and regression checks
All 39 code cells executed in sequence with Python 3.11. The 12 original cells compared equal to commit 81b9aac. The expanded notebook has 121 cells. All 100 numbered interview prompts were counted and local Markdown file references checked. The browser inversion regression now permutes two synthetic rows inside one day before fitting.
