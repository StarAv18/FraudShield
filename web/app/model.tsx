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
          continues to use demo rules. Neither the archive nor a trained model
          is published.
        </small>
      </section>
    </>
  );
}
