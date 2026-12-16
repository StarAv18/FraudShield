# FraudShield • payment and learning paths

```mermaid
flowchart TD
Browser[Next.js • synthetic payment] --> Proxy[Render /api rewrite]
Proxy --> API[FastAPI • UUID, cents, merchant, timestamp]
API --> Lock[Neon session lock and event lookup]
Lock -->|matching retry| Receipt
Lock -->|changed body| Conflict[409]
Lock --> History[Replay strictly earlier attempts on this card]
Lab[Model Lab preview] --> History
History --> Stream[stream.py + context.py • 55 inputs]
Registry[Neon compressed JSON] --> Check[SHA-256, version, schema and weights]
Check --> Engine[release.py • portable scoring]
Stream --> Engine
Engine --> Trees[LightGBM]
Engine --> Other[XGBoost, forest, MLP, logistic comparison]
Other --> Blend[87.5% LightGBM + 12.5% XGBoost]
Trees --> Blend
Blend --> LabResult[Preview and investigation]
Blend --> Cal[Platt transform]
Cal --> Gate{Payment or preview}
Gate -->|Preview| LabResult
Gate -->|Payment| Policy{Calibrated risk}
Policy -->|below 5%| Approve
Policy -->|5% to under 75%| Capacity{Daily review slots}
Policy -->|75% or higher| Block
Capacity -->|available| Verify[Simulated verification]
Capacity -->|full| Hold[Overflow • pending analyst]
Check -->|unavailable in payment| Hold
Approve --> Store
Block --> Store
Hold --> Store
Verify --> Store[Neon • append event and bump revision]
Store --> Receipt
Store --> SSE[Revision stream and polling]
SSE --> Dashboard
Dashboard --> Investigation[Analyst with bearer credential]
Receipt --> Challenge[Verification attempt under lock]
Challenge -->|success| Verified[Verified simulated approval]
Challenge -->|expired or three failures| Investigation
Investigation --> Audit[Append-only feedback]
Audit --> Quarantine[Offline quality gate]
Quarantine -. independent maturity and sampling review required .-> Future[Candidate data]
Sparkov[Private training ZIP] --> Replay[prepare.py • same stream.py]
Replay --> Search[Rolling folds and refit]
Search --> Windows[Blend, calibrate, choose policy, select]
Windows --> Export[Parity test, historical evaluation, package]
Export -->|controlled promotion| Registry
```

The experiment makes no payment writes. The actual checkout runs all five supervised scorers and routes on the calibrated blend. The receipt estimates SHAP in probability units with two random feature orders and their reverses. The actual challenge runs after a durable Review receipt. Its success never rewrites the original decision. An unavailable database cannot durably hold an event, so retry the same UUID after recovery. Historical rows and browser simulations remain distinguishable by version.

**Serialization and scope.** Session row locks order writes. A synthetic timestamp is interpreted as UTC and Sparkov local clock components are mapped to a UTC-like axis without timezone inference. Windows exclude same-second entries. Online replay sorts ties by merchant then amount, offline uses stable file order, so a later last-amount feature can differ after same-card ties. The service is single-region and caches the pinned version per process. Identity consists of an anonymous session capability and one shared analyst credential. Use individual identities, access policies and retention controls before any broader deployment.

**Complexity.** Seven deques amortize timestamp expiry. Peaks scan the current day and week. The server currently replays history per request, requiring a sort plus window scans. Verification history and feed filtering are suitable for demo volumes. An incremental store with monotone queues, snapshots, server-side pagination and an outbox is the scaling path. The SSE generator still issues synchronous DB reads. The 120 POSTs per session per minute limiter is process-local.
