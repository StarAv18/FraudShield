"use client";
import { tabs, Ops, Flow, Compare, pending } from "./operations";
import Model from "./model";
import { useState, useEffect } from "react";
import {
  ShieldCheck,
  Activity,
  ScanLine,
  SlidersHorizontal,
  ArrowUpRight,
  Search,
  X,
  Clock3,
  ShieldAlert,
  CreditCard,
  Layers,
  ChevronRight,
  RotateCcw,
  ShoppingBag,
  Plane,
  Apple,
  Coffee,
  Store,
} from "lucide-react";
import {
  AreaChart,
  Area,
  ResponsiveContainer,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
} from "recharts";
import { pages, cards, shops, call, id, Decision, Input } from "./demo";
const usd = (n: number) =>
  n.toLocaleString("en-US", { style: "currency", currency: "USD" });
const colors = ["#b3f65b", "#ffc572", "#ff818c"],
  actions = ["Approve", "Review", "Block"];
const time = (r: Decision) =>
  new Date(r.event_time).toISOString().slice(11, 16);
const stamp = (n: number) => new Date(n).toISOString().slice(0, 16);
export default function Home() {
  const [info, setInfo] = useState<any>();
  const [rows, set] = useState<Decision[]>([]),
    [tab, go] = useState(0),
    [selected, open] = useState(""),
    [status, state] = useState("Connecting"),
    [err, error] = useState(""),
    [q, search] = useState(""),
    [filter, choose] = useState(""),
    [metric, plot] = useState("Risk"),
    [clock, tick] = useState("2026-01-05T16:31"),
    [card, profile] = useState(cards[0]),
    [shop, merchant] = useState(shops[0]),
    [amount, price] = useState("64.50"),
    [last, receipt] = useState<Input>(),
    [busy, wait] = useState(false);
  async function refresh() {
    try {
      const data: Decision[] = await call("transactions?limit=500");
      set(data);
      if (data.length)
        tick((v) =>
          v > stamp(Date.parse(data[0].event_time))
            ? v
            : stamp(Date.parse(data[0].event_time) + 60000),
        );
      state("Connected");
    } catch {
      state("Stale · retrying");
    }
  }
  useEffect(() => {
    if (!pages)
      call("model/info")
        .then(setInfo)
        .catch(() => error("Model information unavailable"));
    if (location.hash === "#model") go(3);
    let stream: EventSource | undefined,
      done = false;
    call("seed", {})
      .then(() => {
        if (done) return;
        refresh();
        if (!pages) {
          stream = new EventSource("/api/stream?workspace=" + localStorage.sid);
          stream.onmessage = refresh;
          stream.onerror = () => state("Reconnecting");
        }
      })
      .catch((e) => error(e.message));
    const h = setInterval(refresh, 10000);
    window.addEventListener("storage", refresh);
    function close(e: KeyboardEvent) {
      if (e.key === "Escape") open("");
    }
    window.addEventListener("keydown", close);
    return () => {
      done = true;
      clearInterval(h);
      stream?.close();
      window.removeEventListener("storage", refresh);
      window.removeEventListener("keydown", close);
    };
  }, []);
  async function run(fn: () => Promise<void>) {
    wait(true);
    error("");
    try {
      await fn();
      await refresh();
    } catch (e) {
      error(String(e));
    } finally {
      wait(false);
    }
  }
  function purchase(retry = false, burst = false) {
    run(async () => {
      for (let i = 0; i < (burst ? 4 : 1); i++) {
        const p = retry
          ? last!
          : {
              event_id: id(),
              event_time: new Date(
                Date.parse(clock + "Z") + i * 60000,
              ).toISOString(),
              demo_card_id: card,
              merchant_id: shop,
              amount_cents: Math.round(Number(amount) * 100),
            };
        receipt(p);
        await call("transactions", p);
        if (!burst || i === 3) open(p.event_id);
      }
    });
  }
  const current = rows.find((r) => r.event_id === selected),
    counts = actions.map((a) => rows.filter((r) => r.action === a).length),
    n = rows.length || 1;
  const data = rows
    .slice(0, 30)
    .reverse()
    .map((r) => ({
      time: time(r),
      Risk: r.score == null ? null : +(100 * r.score).toFixed(1),
      Amount: r.amount_cents / 100,
    }));
  const filtered = rows.filter(
    (r) =>
      (!filter || filter === r.action) &&
      (r.merchant_id + r.demo_card_id + r.event_id)
        .toLowerCase()
        .includes(q.toLowerCase()),
  );
  return (
    <>
      <header>
        <div className="wrap bar">
          <strong>
            <ShieldCheck />
            FraudShield <small>AI</small>
          </strong>
          <nav>
            {tabs.map((a, i) => {
              const Icon =
                [Activity, ScanLine, SlidersHorizontal, Layers][i] || Activity;
              return (
                <button
                  key={a}
                  className={tab === i ? "active" : ""}
                  onClick={() => {
                    go(i);
                    history.replaceState(
                      null,
                      "",
                      location.pathname + (i === 3 ? "#model" : ""),
                    );
                  }}
                >
                  <Icon />
                  {a}
                </button>
              );
            })}
          </nav>
          <span className="badge">
            {pages ? "Fixture" : info?.version || "Connecting"}
          </span>
          <span className="avatar">AK</span>
        </div>
      </header>
      <main className="wrap">
        <div className="row">
          <span className="sub">
            Synthetic demo • USD　 /　{" "}
            {pages ? (
              <a href="https://fraudshield-demo-xp7b.onrender.com/">
                Fixture only · Open ML app ↗
              </a>
            ) : (
              info?.champion || "Session"
            )}
          </span>
          <span className="sub">● {status}</span>
        </div>
        <div className="row title">
          <h1>
            {[
              "Transaction overview",
              "Customer checkout",
              "Policy sandbox",
              "Model evaluation",
            ][tab] || tabs[tab]}
          </h1>
          <button className="primary" onClick={() => go(tab ? 0 : 1)}>
            {tab ? "View overview" : "New transaction"} <ArrowUpRight />
          </button>
        </div>
        {tab === 0 ? (
          <>
            <div className="stats">
              {[
                "Payment volume",
                "Flagged share",
                "Review backlog",
                "Avg. scoring time",
              ].map((a, i) => {
                const Icon = [CreditCard, ShieldAlert, Layers, Clock3][i];
                return (
                  <section key={a}>
                    <div className="row">
                      {a}
                      <Icon />
                    </div>
                    <b>
                      {
                        [
                          usd(
                            rows.reduce((s, r) => s + r.amount_cents, 0) / 100,
                          ),
                          (((n - counts[0]) / n) * 100).toFixed(1) + "%",
                          rows.filter(pending).length,
                          (
                            rows.reduce((s, r) => s + r.elapsed_ms, 0) / n
                          ).toFixed(2) + " ms",
                        ][i]
                      }
                    </b>
                    <small>
                      {
                        [
                          rows.length + " transactions",
                          counts[1] + counts[2] + " flagged payments",
                          "Awaiting analyst decision",
                          "Excludes network time",
                        ][i]
                      }
                    </small>
                  </section>
                );
              })}
            </div>
            <div className="charts">
              <section>
                <div className="row">
                  <h2>Transaction activity</h2>
                  <select
                    aria-label="Chart metric"
                    value={metric}
                    onChange={(e) => plot(e.target.value)}
                  >
                    <option>Risk</option>
                    <option>Amount</option>
                  </select>
                </div>
                <small>
                  Last {data.length} events ·{" "}
                  {metric === "Risk" ? "score / 100" : "USD"} · UTC
                </small>
                <div style={{ height: 210, marginTop: 18 }}>
                  <ResponsiveContainer width="100%" height="100%">
                    <AreaChart data={data} margin={{ right: 15, top: 8 }}>
                      <defs>
                        <linearGradient id="fill" x1="0" y1="0" x2="0" y2="1">
                          <stop stopColor={colors[0]} stopOpacity=".38" />
                          <stop
                            offset="1"
                            stopColor={colors[0]}
                            stopOpacity=".01"
                          />
                        </linearGradient>
                      </defs>
                      <CartesianGrid
                        vertical={false}
                        stroke="#293341"
                        strokeDasharray="4 5"
                      />
                      <XAxis dataKey="time" tickMargin={10} />
                      <YAxis
                        width={37}
                        domain={[0, metric === "Risk" ? 100 : "auto"]}
                      />
                      <Tooltip
                        contentStyle={{
                          background: "#121922",
                          borderRadius: 12,
                        }}
                      />
                      <Area
                        dataKey={metric}
                        type="monotone"
                        stroke={colors[0]}
                        strokeWidth={2.5}
                        dot={{ r: 3, fill: "#111" }}
                        fill="url(#fill)"
                      />
                    </AreaChart>
                  </ResponsiveContainer>
                </div>
              </section>
              <section>
                <h2>Decision mix</h2>
                <div
                  className="ring"
                  style={{
                    background:
                      "conic-gradient(" +
                      colors[0] +
                      " 0 " +
                      (counts[0] / n) * 100 +
                      "%, " +
                      colors[1] +
                      " 0 " +
                      ((counts[0] + counts[1]) / n) * 100 +
                      "%, " +
                      colors[2] +
                      " 0)",
                  }}
                >
                  <div>
                    <b>{rows.length}</b>
                    <small>Payments</small>
                  </div>
                </div>
                <div className="row">
                  {actions.map((a, i) => (
                    <button
                      key={a}
                      onClick={() => choose(filter === a ? "" : a)}
                    >
                      <i style={{ background: colors[i] }} />
                      {a} {counts[i]}
                    </button>
                  ))}
                </div>
              </section>
            </div>
            <section>
              <div className="row feed">
                <h2>Transaction feed</h2>
                <label>
                  <Search />
                  <input
                    placeholder="Search payments"
                    value={q}
                    onChange={(e) => search(e.target.value)}
                  />
                </label>
                <select
                  aria-label="Filter"
                  value={filter}
                  onChange={(e) => choose(e.target.value)}
                >
                  <option value="">All actions</option>
                  {actions.map((a) => (
                    <option key={a}>{a}</option>
                  ))}
                </select>
              </div>
              <div className="line labels">
                <span>Merchant</span>
                <span>Customer</span>
                <span>Time UTC</span>
                <span>Amount</span>
                <span>Risk / 100</span>
                <span>Action</span>
              </div>
              {filtered.map((r) => {
                const Icon = [ShoppingBag, Coffee, Apple, Plane, Store][
                  shops.indexOf(r.merchant_id)
                ];
                return (
                  <button
                    className="line"
                    key={r.event_id}
                    onClick={() => open(r.event_id)}
                  >
                    <strong>
                      <Icon />
                      {r.merchant_id}
                    </strong>
                    <span>{r.demo_card_id}</span>
                    <span>{time(r)}</span>
                    <span>{usd(r.amount_cents / 100)}</span>
                    <span>
                      {r.score == null ? "—" : (r.score * 100).toFixed(1)}
                    </span>
                    <em className={r.action}>
                      {r.action}
                      {r.audit.length ? " ✓" : ""}
                    </em>
                    <ChevronRight />
                  </button>
                );
              })}
              {!filtered.length && <p>No payments to display</p>}
            </section>
          </>
        ) : tab === 1 ? (
          <section className="form">
            <h2>Simulate a purchase</h2>
            <p>No funds move. Only synthetic profiles are available.</p>
            <form
              onSubmit={(e) => {
                e.preventDefault();
                purchase();
              }}
            >
              Profile
              <select value={card} onChange={(e) => profile(e.target.value)}>
                {cards.map((c) => (
                  <option key={c}>{c}</option>
                ))}
              </select>
              <small>
                {rows.filter((r) => r.demo_card_id === card).length} purchases ·{" "}
                {usd(
                  rows
                    .filter((r) => r.demo_card_id === card)
                    .reduce((s, r) => s + r.amount_cents, 0) / 100,
                )}{" "}
                spent
              </small>
              Merchant
              <select value={shop} onChange={(e) => merchant(e.target.value)}>
                {shops.map((c) => (
                  <option key={c}>{c}</option>
                ))}
              </select>
              <small>
                {info?.categories?.[shop]} ·{" "}
                {info?.shops?.[shop]?.slice(1).join(", ")} ·{" "}
                {info?.version || "Fixture"}
              </small>
              <details>
                <summary>Previous transactions</summary>
                {rows
                  .filter((r) => r.demo_card_id === card)
                  .slice(0, 10)
                  .map((r) => (
                    <p key={r.event_id}>
                      {r.merchant_id} · {usd(r.amount_cents / 100)} · {time(r)}
                    </p>
                  ))}
              </details>
              Amount in USD
              <input
                required
                type="number"
                min=".01"
                max="1000000"
                step=".01"
                value={amount}
                onChange={(e) => price(e.target.value)}
              />
              Clock UTC
              <input
                required
                type="datetime-local"
                value={clock}
                onChange={(e) => tick(e.target.value)}
              />
              <button className="primary" disabled={busy}>
                {busy ? "Scoring…" : "Submit payment"} <ArrowUpRight />
              </button>
            </form>
            <div className="row">
              <button disabled={!last || busy} onClick={() => purchase(true)}>
                Retry last ID
              </button>
              <button
                disabled={busy || !(+amount > 0 && +amount <= 1e6) || !clock}
                onClick={() => purchase(false, true)}
              >
                Burst × 4
              </button>
            </div>
          </section>
        ) : tab === 2 ? (
          <Lab rows={rows.filter((r) => r.label != null && r.score != null)} />
        ) : null}
        <div hidden={tab !== 3}>
          <Compare info={info} clock={clock} />
          <Model />
        </div>
        {tab >= 4 && (
          <Ops key={tab} tab={tab} rows={rows} open={open} info={info} />
        )}
        <footer className="row">
          <a href="https://github.com/StarAv18/FraudShield">GitHub</a>
          <small>Developed by Aman Kumar · IIT Delhi</small>
          <button
            onClick={() => {
              if (confirm("Start a fresh six-payment workspace?")) {
                localStorage.sid = id();
                location.reload();
              }
            }}
          >
            <RotateCcw /> Reset demo
          </button>
        </footer>
      </main>
      {current && (
        <div className="shade" onClick={() => open("")}>
          <aside onClick={(e) => e.stopPropagation()}>
            <div className="row">
              <h2>Receipt · {current.model_version || "Fixture"}</h2>
              <button autoFocus aria-label="Close" onClick={() => open("")}>
                <X />
              </button>
            </div>
            <b>{usd(current.amount_cents / 100)}</b>
            <em className={current.action}>
              {current.action} ·{" "}
              {current.score == null
                ? "Unavailable"
                : (100 * current.score).toFixed(2) + "/100"}
            </em>
            <p>
              {current.demo_card_id} → {current.merchant_id}
            </p>
            <small>
              {current.event_time}
              <br />
              {current.event_id}
            </small>
            <p>
              {current.elapsed_ms.toFixed(2)} ms ·{" "}
              {current.audit.at(-1)?.outcome ||
                current.status ||
                current.action}
            </p>
            <Flow r={current} />
            {current.status === "Verification pending" &&
              !current.audit.length &&
              !pages && (
                <section>
                  <h3>Simulated verification</h3>
                  <p>
                    No real codes. Five minutes and three attempts before
                    analyst escalation.
                  </p>
                  {["pass", "fail"].map((result) => (
                    <button
                      key={result}
                      className="primary"
                      disabled={busy}
                      onClick={() =>
                        run(async () => {
                          await call("verify", {
                            event_id: selected,
                            result,
                            attempt: (current.checks?.length || 0) + 1,
                          });
                        })
                      }
                    >
                      Simulate {result}
                    </button>
                  ))}
                </section>
              )}
            {current.overflow && (
              <p>Capacity exceeded · held for analyst review</p>
            )}
            {current.score != null && (
              <>
                <h3>
                  {current.score_type === "ML"
                    ? current.champion === "Ensemble"
                      ? "Ensemble · approximate SHAP"
                      : "LightGBM · single-reference SHAP"
                    : "Rule contributions"}
                </h3>
                <p>
                  {current.score_type === "ML"
                    ? current.champion === "Ensemble"
                      ? `Estimated changes in percentage points from a reference score of ${((current.base ?? 0) * 100).toFixed(3)}%. These describe associations.`
                      : "Signed raw margin changes before calibration."
                    : "Rules v1 • base 2.5 points"}
                </p>
                {Object.entries(current.reasons)
                  .filter(([, v]) => v !== 0)
                  .sort((a, b) => Math.abs(b[1]) - Math.abs(a[1]))
                  .map(([k, v]) => (
                    <div className="row factor" key={k}>
                      {k}
                      <span style={{ color: v > 0 ? "#fba88e" : "#62e0bd" }}>
                        {v > 0 ? "+" : ""}
                        {(current.score_type === "ML" &&
                        current.champion !== "Ensemble"
                          ? v
                          : 100 * v
                        ).toFixed(3)}
                      </span>
                    </div>
                  ))}
                <p>
                  30-day mean {usd(current.features.mean)} ·{" "}
                  {current.features.day} prior in 24h · {current.features.five}{" "}
                  in 5 minutes
                </p>
                {current.individual && (
                  <>
                    <p>
                      {current.features.category} ·{" "}
                      {current.features.km?.toFixed(1)} km from home · deviation{" "}
                      {current.features.geo_delta?.toFixed(1)} km ·{" "}
                      {current.features.new_merchant ? "New" : "Known"} merchant
                    </p>
                    <details>
                      <summary>Raw predictions and blend weights</summary>
                      {Object.entries(current.individual).map(([k, v]) => (
                        <p key={k}>
                          {k} · {(v * 100).toFixed(3)}% · weight{" "}
                          {current.weights?.[k] ?? "—"}
                        </p>
                      ))}
                    </details>
                  </>
                )}
              </>
            )}
            {current.checks?.map((c) => (
              <p key={c.at}>
                {c.at} · {c.result} · {c.outcome}
              </p>
            ))}
            <h3>Audit trail</h3>
            {current.label != null && (
              <p>Scenario truth · {current.label ? "Fraud" : "Legitimate"}</p>
            )}
            {current.audit.map((a, i) => (
              <p key={i}>
                {a.at} · {a.outcome} · {a.note}
              </p>
            ))}
            <form
              onSubmit={(e) => {
                e.preventDefault();
                const form = e.currentTarget;
                const f = new FormData(form);
                run(async () => {
                  await call(
                    "reviews",
                    {
                      event_id: selected,
                      version: current.audit.length,
                      note: f.get("note"),
                      outcome: f.get("outcome"),
                    },
                    String(f.get("key")),
                  );
                  form.reset();
                });
              }}
            >
              <select name="outcome">
                <option>Legitimate</option>
                <option>Fraud</option>
                <option>Investigate</option>
                <option>Verification pending</option>
              </select>
              <input
                required
                name="note"
                maxLength={500}
                placeholder="Review note"
              />
              {!pages && (
                <input
                  required
                  type="password"
                  name="key"
                  placeholder="Analyst key"
                />
              )}
              <button className="primary" disabled={busy}>
                {pages ? "Save simulated review" : "Save review"}
              </button>
            </form>
          </aside>
        </div>
      )}
      {err && (
        <button className="error" onClick={() => error("")}>
          {err} ×
        </button>
      )}
    </>
  );
}
function Lab({ rows }: { rows: Decision[] }) {
  const [params, change] = useState([40, 80, 20, 2, 10, 90]);
  const [l, h, cap, c, b, rate] = params;
  let review = 0,
    miss = 0,
    falseBlock = 0,
    cost = 0,
    overflow = 0;
  for (const r of [...rows].reverse()) {
    if (r.score * 100 >= h) {
      if (!r.label) {
        falseBlock++;
        cost += b;
      }
    } else if (r.score * 100 >= l && review < cap) {
      review++;
      cost += c + (r.label ? (r.amount_cents / 100) * (1 - rate / 100) : 0);
    } else {
      if (r.score * 100 >= l) {
        overflow++;
        cost += c;
        continue;
      }
      if (r.label) {
        miss++;
        cost += r.amount_cents / 100;
      }
    }
  }
  return (
    <section className="form">
      <h2>What would change?</h2>
      <p>
        Hypothetical · six labelled fixtures on one day. No model metrics.
        Excess reviews remain on hold. Blocks prevent all fraud in this
        simulation.
      </p>
      {[
        "Review at",
        "Block at",
        "Daily review limit",
        "Review cost $",
        "False block cost $",
        "Fraud value caught in review %",
      ].map((s, i) => (
        <label key={s}>
          {s} · {params[i]}
          <input
            type="range"
            min={[0, l, 0, 0, 0, 50][i]}
            max={[h, 100, 20, 20, 100, 100][i]}
            value={params[i]}
            onChange={(e) =>
              change(params.map((v, j) => (i === j ? +e.target.value : v)))
            }
          />
        </label>
      ))}
      <b>{usd(cost)}</b>Estimated cost
      <p>
        {review} reviews · {falseBlock} false blocks · {miss} approved fraud ·{" "}
        {overflow} over capacity
      </p>
    </section>
  );
}
