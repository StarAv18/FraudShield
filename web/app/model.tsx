import { pages } from "./demo";
import { useEffect, useRef, useState } from "react";
import type { evaluate } from "./experiment";
type Report = ReturnType<typeof evaluate>;
const pct = (n: number | null) =>
  n === null ? "N/A" : (n * 100).toFixed(3) + "%";
export default function Model() {
  const worker = useRef<Worker | null>(null);
  const [status, setStatus] = useState(""),
    [result, set] = useState<Report>(),
    [busy, run] = useState(false);
  useEffect(() => () => worker.current?.terminate(), []);
  function finish(msg: string) {
    worker.current?.terminate();
    run(false);
    setStatus(msg);
  }
  function start(file: File) {
    set(undefined);
    run(true);
    setStatus("Starting private evaluation…");
    const w = (worker.current = new Worker(
      new URL("./train.worker.ts", import.meta.url),
    ));
    w.onmessage = ({ data }) => {
      if (data.error) finish(data.error);
      else if (data.result) {
        set(data.result);
        finish("Evaluation complete");
      } else setStatus(data.message);
    };
    w.onerror = () =>
      finish(
        "Training stopped. Check available memory and try a desktop browser.",
      );
    w.postMessage(file);
  }
  return (
    <>
      {pages ? (
        <p>
          <a href="https://fraudshield-demo-xp7b.onrender.com/#model">
            Launch the trained models on Render without uploading a file →
          </a>
        </p>
      ) : (
        <HostedModel />
      )}
      <section className="experiment">
        <div>
          <h2>Sparkov · private evaluation</h2>
          <p>
            Choose the original ZIP containing fraudTrain.csv and fraudTest.csv.
            Processing stays on this device. Use a desktop browser with at least
            2 GB of free memory.
          </p>
          <small>
            52 boosted trees · first 80% for fitting · final 20% for F1
            threshold selection · separate test file
          </small>
        </div>
        {busy ? (
          <button onClick={() => finish("Cancelled")}>Cancel run</button>
        ) : (
          <label className="primary">
            Choose dataset
            <input
              type="file"
              accept=".zip"
              onChange={(e) => {
                const file = e.target.files?.[0];
                if (file) start(file);
              }}
            />
          </label>
        )}
      </section>
      <p role="status">{status}</p>
      {result && (
        <>
          <div className="stats">
            {[
              ["Test accuracy", pct(result.accuracy)],
              ["Fraud recall", pct(result.recall)],
              ["Precision", pct(result.precision)],
              ["F1 score", pct(result.f1)],
            ].map(([label, value]) => (
              <section key={label}>
                {label}
                <b>{value}</b>
              </section>
            ))}
          </div>
          <section>
            <h2>Against approving every payment</h2>
            <p>
              Always approving scores {pct(result.baseline)} accuracy with zero
              recall. This run{" "}
              {result.accuracy > 0.98 ? "exceeded" : "did not exceed"} 98%
              accuracy and{" "}
              {result.accuracy > result.baseline ? "beat" : "did not beat"} that
              baseline. Average precision was {pct(result.averagePrecision)}.
            </p>
            <div className="stats">
              {[
                ["Fraud caught", result.tp],
                ["Fraud missed", result.fn],
                ["False alerts", result.fp],
                ["Correct approvals", result.tn],
              ].map(([key, value]) => (
                <section key={key}>
                  {key}
                  <b>{value.toLocaleString()}</b>
                </section>
              ))}
            </div>
            <p>
              {result.test.toLocaleString()} holdout rows · score threshold{" "}
              {result.threshold.toFixed(4)}
            </p>
            <button
              className="primary"
              onClick={() => {
                const a = document.createElement("a");
                a.href = URL.createObjectURL(
                  new Blob([JSON.stringify(result, null, 2)], {
                    type: "application/json",
                  }),
                );
                a.download = "fraudshield-evaluation.json";
                a.click();
                setTimeout(() => URL.revokeObjectURL(a.href), 5000);
              }}
            >
              Download report
            </button>
          </section>
        </>
      )}
      <section>
        <h2>How to interpret this run</h2>
        <p>
          Fraud recall measures how many fraudulent payments were caught.
          Precision measures how many alerts were correct. High accuracy alone
          can hide missed fraud. Use a fresh test period after changing the
          model.
        </p>
        <small>
          Local experiment only. Closing this page clears results. The checkout
          keeps its existing policy. No uploaded data or browser-trained model
          is published.
        </small>
      </section>
    </>
  );
}

function HostedModel() {
  const [engine, selectEngine] = useState("history");
  const [result, set] = useState<{
    categories: string[];
    score: number;
    version: string;
    threshold: number;
    metrics: {
      roc_auc: number;
      average_precision: number;
      precision?: number;
      recall?: number;
      test_rows?: number;
    };
  }>();
  const [message, status] = useState("");
  async function score(query: string) {
    status("Scoring…");
    try {
      const response = await fetch("/api/model?" + query, {
        cache: "no-store",
      });
      if (response.status === 422) {
        status(
          "Check the history. Counts and maximum amounts must agree with the time since the last payment.",
        );
        return;
      }
      if (!response.ok) throw Error();
      set(await response.json());
      status("");
    } catch {
      status("Hosted model unavailable. Try again later.");
    }
  }
  return (
    <section className="hosted">
      <div>
        <h2>Historical Sparkov models</h2>
        <p>
          Try a $24.84 synthetic purchase after a $1,063.03 payment earlier in
          the day. Score it with history, then switch models to see how the
          alert changes. Only use fictional data. Checkout uses the deployed model above.
        </p>
        <form
          inert={message === "Scoring…"}
          onChange={() => {
            set(undefined);
            status("");
          }}
          onSubmit={(e) => {
            e.preventDefault();
            set(undefined);
            void score(
              new URLSearchParams(
                Array.from(
                  new FormData(e.currentTarget),
                  ([k, v]) => [k, String(v)] as [string, string],
                ),
              ).toString(),
            );
          }}
        >
          <label>
            USD{" "}
            <input
              required
              type="number"
              name="amount"
              min="0"
              max="1000000"
              step="0.01"
              defaultValue="24.84"
            />
          </label>
          <label>
            {" "}
            Hour{" "}
            <input
              required
              type="number"
              name="hour"
              min="0"
              max="23"
              defaultValue="22"
            />
          </label>
          <label>
            {" "}
            Category{" "}
            <select name="category" defaultValue="health_fitness">
              {(
                result?.categories ?? [
                  "entertainment",
                  "food_dining",
                  "gas_transport",
                  "grocery_net",
                  "grocery_pos",
                  "health_fitness",
                  "home",
                  "kids_pets",
                  "misc_net",
                  "misc_pos",
                  "personal_care",
                  "shopping_net",
                  "shopping_pos",
                  "travel",
                ]
              ).map((c) => (
                <option key={c}>{c}</option>
              ))}
            </select>
          </label>
          <label>
            {" "}
            Model{" "}
            <select
              name="engine"
              value={engine}
              onChange={(e) => selectEngine(e.target.value)}
            >
              <option value="history">LightGBM + history</option>
              <option value="default">XGBoost</option>
              <option value="lightgbm">LightGBM only</option>
            </select>
          </label>
          {engine === "history" && (
            <fieldset>
              <legend>Earlier payments on this synthetic card</legend>
              {(
                [
                  ["minutes", "Minutes since last", 1120],
                  ["previous", "Last amount ($)", 21.69],
                  ["recent", "Count · 6 hours", 0],
                  ["day", "Count · 24 hours", 4],
                  ["week", "Count · 7 days", 29],
                  ["average", "Average · 7 days ($)", 160.27],
                  ["peak_day", "Maximum · 24 hours ($)", 1063.03],
                  ["peak_week", "Maximum · 7 days ($)", 1063.03],
                ] as const
              ).map(([name, label, value]) => (
                <label key={name}>
                  {label}
                  <input
                    name={name}
                    required
                    type="number"
                    min={name === "minutes" ? -1 : 0}
                    step={label.includes("$") ? 0.01 : 1}
                    defaultValue={value}
                  />
                </label>
              ))}
            </fieldset>
          )}
          <button disabled={message === "Scoring…"}>Score example</button>
        </form>
        <p aria-live="polite">
          {message || (result && "Last fraud score · " + pct(result.score))}
          {result && !message && (
            <>
              {" "}
              · {result.score >= result.threshold ? "Flagged" : "Not flagged"}
            </>
          )}
        </p>
        {result && (
          <small>
            {result.version} · Synthetic test ROC AUC{" "}
            {result.metrics.roc_auc.toFixed(4)} · Average precision{" "}
            {result.metrics.average_precision.toFixed(4)}
            {result.metrics.precision != null &&
              result.metrics.recall != null && (
                <>
                  {" "}
                  · Precision {pct(result.metrics.precision)} · Recall{" "}
                  {pct(result.metrics.recall)} at cutoff {pct(result.threshold)}
                </>
              )}
          </small>
        )}
      </div>
    </section>
  );
}
