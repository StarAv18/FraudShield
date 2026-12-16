# Debugging journey

|Observed symptom|Cause and change|Regression evidence|
|---|---|---|
|Catalog showed ML while payments used rules|Two independent entry points. Both now call classify with the same replay.|Compare and checkout parity test|
|Exhausted queue could approve|Overflow fell through an approval branch. Keep Review and require an analyst.|Overflow test and policy simulation|
|Original CSV failed ordered-input assertion|February 28, 2019 restarted after 23:59:40. Stable sorting and same-time buffering restore event order.|Integrity report and shuffled browser fixture|
|Numbers were editable programmatically but invisible|The upload CSS also hid numeric inputs. Hosted controls use a separate selector.|Computed opacity assertion|
|SQLite failed private bundle installation|The service uses PostgreSQL JSONB and separate connections. Use an isolated PostgreSQL instance.|Local database tests|
|First frontend smoke saw connection refused|Static compilation was still finishing. Wait for server readiness before navigation.|Browser rerun and CI readiness polling|
|Pages regression timed out|A local test copy still searched for Policy lab after the tab became Business impact. Updated the selector.|Desktop and mobile retry|
|Calibration did not guarantee fewer alerts|The early verification boundary treats a missed fraud as expensive. Inspect both cutoffs and do not substitute balanced metrics for live routing.|Release manifest and validation costs|
