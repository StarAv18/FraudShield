import json
import os
import resource
import time
import uuid
from concurrent.futures import ThreadPoolExecutor

import httpx
import numpy as np

results = []
with httpx.Client(
    base_url="http://127.0.0.1:" + os.getenv("LOCAL_PORT", "8100"), timeout=20
) as client:

    def request(i):
        p = {
            "event_id": str(uuid.uuid4()),
            "event_time": "2026-01-06T10:00:00Z",
            "amount_cents": 5000,
            "demo_card_id": "Maya Chen",
            "merchant_id": "Green Basket",
        }
        t = time.monotonic()
        response = client.post(
            "/transactions", json=p, headers={"X-Session": sessions[i % 100]}
        )
        return (
            time.monotonic() - t
        ) * 1000, response.status_code != 200 or response.json().get("score") is None

    for n in [1, 10]:
        sessions = [str(uuid.uuid4()) for _ in range(100)]
        for i in range(20):
            request(i)
        start = time.monotonic()
        with ThreadPoolExecutor(n) as pool:
            times, errors = zip(*pool.map(request, range(1000)), strict=False)
        results.append(
            {
                "concurrency": n,
                "requests": 1000,
                "p50_p95_p99_ms": np.percentile(times, [50, 95, 99]).tolist(),
                "errors": sum(errors),
                "rps": 1000 / (time.monotonic() - start),
                "client_peak_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
            }
        )
print(json.dumps(results, indent=2))
