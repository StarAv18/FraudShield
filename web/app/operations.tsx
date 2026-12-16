import { useState, useEffect } from "react";
import { call, cards, shops, id, Decision, pages } from "./demo";
export const tabs = [
  "Overview",
  "Payment simulator",
  "Business impact",
  "Model lab",
  "Live transaction monitor",
  "Risk intelligence",
  "Customer profiles",
  "Investigation centre",
  "Model monitoring",
  "Architecture and documentation",
];
const money = (n: number) =>
  n.toLocaleString("en-US", { style: "currency", currency: "USD" });
const pct = (n: number) => (n * 100).toFixed(2) + "%";
const repo = "https://github.com/StarAv18/FraudShield";
export function pending(r: Decision) {
  const last = r.audit.at(-1)?.outcome;
  if (last) return ["Investigate", "Verification pending"].includes(last);
  return (
    r.action === "Hold" ||
    (r.action === "Review" && !r.status?.startsWith("Verified"))
  );
}
export function Flow({ r }: { r: Decision }) {
  const [step, set] = useState(0);
  const stages =
    r.score == null
      ? ["Received", "Unavailable • held", "Recorded"]
      : r.score_type === "ML"
        ? [
            "Received",
            "History computed",
            "Five models scored",
            "Blend compared",
            "Calibrated ensemble",
            r.action,
            "Recorded",
          ]
        : ["Received", "Fixture rules", r.action, "Recorded"];
  return (
    <>
      <div className="flow">
        {stages.map((s, i) => (
          <button
            type="button"
            className={i === step ? "active" : ""}
            key={i}
            onClick={() => set(i)}
          >
            {i + 1} · {s}
          </button>
        ))}
      </div>
      <small>
        {stages[step]} ·{" "}
        {
          [
            r.event_id,
            r.features.category || r.status || r.merchant_id,
            Object.keys(r.individual || {}).join(", ") || r.action,
            r.individual ? pct(r.individual.Ensemble) : "",
            r.score == null ? "Held" : pct(r.score),
            r.status || r.action,
            r.model_version,
          ][step]
        }
      </small>
    </>
  );
}
export function Ops({
  tab,
  rows,
  open,
  info,
}: {
  tab: number;
  rows: Decision[];
  open: (s: string) => void;
  info: any;
}) {
  const [q, search] = useState(""),
    [sort, order] = useState("time"),
    [page, turn] = useState(0),
    [monitor, set] = useState<any>();
  useEffect(() => {
    if (tab === 8 && !pages)
      call("monitoring")
        .then(set)
        .catch(() => set({ status: "Unavailable" }));
  }, [rows, tab]);
  const data = rows
    .filter(
      (r) =>
        (tab !== 7 || r.action !== "Approve" || r.audit.length) &&
        [
          r.demo_card_id,
          r.merchant_id,
          r.event_id,
          r.action,
          r.status,
          r.model_version,
        ]
          .join(" ")
          .toLowerCase()
          .includes(q.toLowerCase()),
    )
    .sort((a, b) =>
      sort === "risk"
        ? b.score - a.score
        : sort === "value"
          ? b.amount_cents - a.amount_cents
          : 0,
    );
  const pageCount = Math.max(1, Math.ceil(data.length / 10));
  const position = Math.min(pageCount - 1, page);
  const live = rows.filter((r) => r.score_type === "ML");
  const exposure = (a: Decision[]) =>
    money(a.reduce((n, r) => n + (r.score * r.amount_cents) / 100, 0));
  const decisions = rows.filter((r) => r.label != null);
  if (tab === 9)
    return (
      <section>
        <h2>Replay a recorded payment</h2>
        <p>
          Select a stage to inspect its output. Comparisons do not change the
          deployed policy.
        </p>
        {rows[0] && <Flow r={rows[0]} />}
        <p>
          Next.js → FastAPI → session lock → scoring → Neon PostgreSQL →
          server-sent event → analyst review. Pages stores its fixture locally.
        </p>
        <a href={repo + "/blob/main/docs/PROJECT_ARCHITECTURE.md"}>
          Architecture
        </a>{" "}
        ·{" "}
        <a href={repo + "/blob/main/notebooks/Learning.ipynb"}>
          Learning notebook
        </a>
      </section>
    );
  if (tab === 6)
    return (
      <div className="deck">
        {cards.map((c) => {
          const a = rows.filter((r) => r.demo_card_id === c);
          return (
            <section key={c}>
              <h2>{c}</h2>
              <p>
                {a.length} purchases ·{" "}
                {money(a.reduce((t, r) => t + r.amount_cents, 0) / 100)} total
              </p>
              {a.slice(0, 10).map((r) => (
                <button key={r.event_id} onClick={() => open(r.event_id)}>
                  {r.merchant_id} · {money(r.amount_cents / 100)} · {r.action}
                </button>
              ))}
            </section>
          );
        })}
      </div>
    );
  if (tab === 8)
    return (
      <section>
        <h2>
          {pages
            ? "Browser fixture"
            : monitor?.champion || monitor?.status || "Checking model…"}
        </h2>
        <p>
          Latest 500 workspace events. Amount PSI compares six value bands to
          the blending period. Analyst Brier is selection-biased. Error counts
          reset on restart.
        </p>
        <div className="deck">
          {Object.entries(monitor || {})
            .filter(([, v]) => typeof v !== "object" || v == null)
            .map(([k, v]) => (
              <div key={k}>
                <small>{k.replaceAll("_", " ")}</small>
                <b>{v == null ? "—" : String(v)}</b>
              </div>
            ))}
        </div>
        <p>Amount bands · under $10 / $50 / $100 / $250 / $500 / higher</p>
        {monitor?.amount_bins?.join(" · ")}
      </section>
    );
  if (tab === 5)
    return (
      <section>
        <h2>Estimated exposure</h2>
        <p>
          Probability × amount for ML decisions. Prevented loss assumes blocked
          attempts would have settled. These are scenario estimates.
        </p>
        <div className="deck">
          {[
            [
              "Approved exposure",
              exposure(live.filter((r) => r.action === "Approve")),
            ],
            [
              "Estimated prevented",
              exposure(live.filter((r) => r.action === "Block")),
            ],
            ["Pending", rows.filter(pending).length],
            [
              "Seed false alerts",
              decisions.filter((r) => r.label === 0 && r.action !== "Approve")
                .length,
            ],
            [
              "Verification pending",
              rows.filter(
                (r) => pending(r) && r.status === "Verification pending",
              ).length,
            ],
            [
              "Manual queue",
              rows.filter(
                (r) => pending(r) && r.status !== "Verification pending",
              ).length,
            ],
          ].map(([k, v]) => (
            <div key={k}>
              <small>{k}</small>
              <b>{v}</b>
            </div>
          ))}
        </div>
        <h2>Risk distribution · {info?.version}</h2>
        {Array.from({ length: 10 }, (_, i) => {
          const n = live.filter(
            (r) => Math.min(9, Math.floor(10 * r.score)) === i,
          ).length;
          return (
            <p key={i}>
              {i * 10}–{i * 10 + 10}%{" "}
              <progress max={live.length || 1} value={n} /> {n}
            </p>
          );
        })}
        {["Approve", "Review", "Block", "Hold"].map((k) => (
          <span key={k}>
            {k}{" "}
            {pct(
              rows.filter((r) => r.action === k).length / (rows.length || 1),
            )}{" "}
            ·{" "}
          </span>
        ))}
      </section>
    );
  return (
    <section>
      <div className="flow">
        <input
          aria-label="Find transaction"
          placeholder="Search name, status, ID"
          value={q}
          onChange={(e) => {
            search(e.target.value);
            turn(0);
          }}
        />
        <select aria-label="Order by" onChange={(e) => order(e.target.value)}>
          <option value="time">Newest</option>
          <option value="risk">Highest risk</option>
          <option value="value">Largest first</option>
        </select>
        <small>{data.length} results · latest 500</small>
      </div>
      {data.slice(position * 10, position * 10 + 10).map((r) => (
        <button
          className="record"
          key={r.event_id}
          onClick={() => open(r.event_id)}
        >
          <span>
            {r.demo_card_id} · {r.merchant_id} · {money(r.amount_cents / 100)}
            <br />
            <small>
              {r.event_time} · {r.event_id}
            </small>
          </span>
          <span>
            {r.action} · {r.score == null ? "—" : pct(r.score)} ·{" "}
            {r.audit.at(-1)?.outcome || r.status || "Recorded"}
            <br />
            <small>
              {r.model_version || "Fixture"} · {r.elapsed_ms.toFixed(2)} ms ·{" "}
              {
                Object.entries(r.reasons).sort(
                  (a, b) => Math.abs(b[1]) - Math.abs(a[1]),
                )[0]?.[0]
              }
            </small>
          </span>
        </button>
      ))}
      <div className="flow">
        <button disabled={!position} onClick={() => turn(position - 1)}>
          Previous
        </button>
        {position + 1} / {pageCount}
        <button
          disabled={position + 1 >= pageCount}
          onClick={() => turn(position + 1)}
        >
          Next
        </button>
      </div>
    </section>
  );
}
function Curve({ points, title }: { points: number[][]; title: string }) {
  return (
    <div>
      <small>{title}</small>
      <svg
        viewBox="0 0 160 100"
        role="img"
        aria-label={title}
        className="curve"
      >
        <path stroke="#39495a" d="M0 100L160 0 M0 50H160 M80 0V100" />
        <polyline
          fill="none"
          stroke="#55e3cb"
          strokeWidth="2"
          points={points
            .map(([x, y]) => 160 * x + "," + (100 - 100 * y))
            .join(" ")}
        />
      </svg>
      <small>0 → 1 on both axes</small>
    </div>
  );
}
export function Compare({ info, clock }: { info: any; clock: string }) {
  const [name, select] = useState("Ensemble"),
    [result, set] = useState<Decision>(),
    [error, status] = useState(""),
    [weights, adjust] = useState<Record<string, number>>({}),
    [cut, threshold] = useState(0.3);
  if (!info?.evaluation?.Ensemble)
    return (
      <p>
        {pages ? (
          <a href="https://fraudshield-demo-xp7b.onrender.com/#model">
            Launch the ML deployment
          </a>
        ) : (
          "Checkout comparison requires the active ML release."
        )}
      </p>
    );
  const m = info.evaluation[name],
    w = { ...info.weights, ...weights } as Record<string, number>,
    total = Object.values(w).reduce((a, b) => a + b, 0);
  const blended =
    result?.individual && total
      ? Object.entries(w).reduce(
          (a, [k, v]) => a + v * result.individual![k],
          0,
        ) / total
      : null;
  return (
    <section className="hosted">
      <h2>
        Checkout model · {info.champion} / {info.version}
      </h2>
      <p>
        Score a synthetic payment using this workspace’s earlier purchases. No
        payment is saved. Verify from {pct(info.policy.low)} and block from{" "}
        {pct(info.policy.high)}.
      </p>
      <form
        onChange={() => set(undefined)}
        onSubmit={async (e) => {
          e.preventDefault();
          const form = new FormData(e.currentTarget);
          status("Scoring…");
          try {
            set(
              await call("model/compare", {
                demo_card_id: form.get("card"),
                merchant_id: form.get("shop"),
                amount_cents: Math.round(Number(form.get("usd")) * 100),
                event_time: new Date(clock + "Z").toISOString(),
                event_id: id(),
              }),
            );
            status("");
          } catch (err) {
            status(String(err));
          }
        }}
      >
        <label>
          Customer
          <select name="card">
            {cards.map((c) => (
              <option key={c}>{c}</option>
            ))}
          </select>
        </label>
        <label>
          Merchant
          <select name="shop">
            {shops.map((c) => (
              <option key={c}>{c}</option>
            ))}
          </select>
        </label>
        <label>
          USD
          <input
            name="usd"
            type="number"
            min=".01"
            step=".01"
            required
            defaultValue="600"
          />
        </label>
        <button className="primary">Compare models</button>
      </form>
      <p aria-live="polite">
        {error ||
          (result &&
            `${clock} UTC · calibrated ${pct(result.score)} · ${result.action}`)}
      </p>
      {result && (
        <>
          <h3>Raw outputs · experimental blend</h3>
          <p>
            Adjust relative weights. The experimental cutoff and blend stay in
            this browser.
          </p>
          <div className="deck">
            {Object.entries(result.individual || {}).map(([k, v]) => (
              <div key={k}>
                {k} · {pct(v)}
                {k in w && (
                  <label>
                    Weight {w[k]}
                    <input
                      type="range"
                      min="0"
                      max="1"
                      step=".025"
                      value={w[k]}
                      onChange={(e) =>
                        adjust({ ...weights, [k]: +e.target.value })
                      }
                    />
                  </label>
                )}
              </div>
            ))}
          </div>
          <label>
            Cutoff {pct(cut)}
            <input
              type="range"
              max="1"
              step=".01"
              value={cut}
              onChange={(e) => threshold(+e.target.value)}
            />
          </label>
          <p>
            {blended == null
              ? "Select a positive weight"
              : pct(blended) + (blended >= cut ? " · Flag" : " · Pass")}
          </p>
        </>
      )}
      <h3>Reused Sparkov benchmark · alerts include verification</h3>
      <select
        aria-label="Comparison model"
        value={name}
        onChange={(e) => select(e.target.value)}
      >
        {Object.keys(info.evaluation).map((k) => (
          <option key={k}>{k}</option>
        ))}
      </select>
      <p>
        Precision {pct(m.precision)} · Recall {pct(m.recall)} · AP{" "}
        {m.ap.toFixed(4)} · Brier {m.brier.toFixed(5)} · cutoff{" "}
        {m.policy?.low ?? "—"}
      </p>
      <p>
        TP {m.tp} · FP {m.fp} · TN {m.tn} · FN {m.fn}{" "}
        {m.perf && (
          <>
            {" "}
            · {m.perf.ms.toFixed(3)} ms local ·{" "}
            {(m.perf.bytes / 1024).toFixed(1)} KiB JSON
          </>
        )}
      </p>
      <div className="deck">
        <Curve points={m.pr} title="Recall → precision" />
        <Curve points={m.roc} title="False positive rate → recall" />
        <Curve points={m.bins} title="Predicted → observed" />
      </div>
      {m.importance && (
        <details>
          <summary>Approximate SHAP · mean absolute probability change</summary>
          {Object.entries(m.importance).map(([k, v]) => (
            <p key={k}>
              {k}{" "}
              <progress
                value={Number(v)}
                max={Math.max(...Object.values(m.importance).map(Number))}
              />{" "}
              {Number(v).toFixed(3)}
            </p>
          ))}
          <a href={repo + "/blob/main/reports/shap.png"}>
            See summary and waterfall
          </a>
        </details>
      )}
    </section>
  );
}
