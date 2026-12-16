export const pages = process.env.NEXT_PUBLIC_STATIC === "1";
export const cards = ["Maya Chen", "Leo Patel", "Zoe Park"],
  shops = [
    "Green Basket",
    "Blue Bottle",
    "Apple Store",
    "Pacific Air",
    "Nova Market",
  ];
export type Input = {
  event_id: string;
  event_time: string;
  demo_card_id: string;
  merchant_id: string;
  amount_cents: number;
};
export type Decision = Input & {
  score: number;
  score_type?: string;
  model_version?: string;
  status?: string;
  checks?: { at: string; outcome: string; result: string }[];
  individual?: Record<string, number>;
  weights?: Record<string, number>;
  action: string;
  features: {
    mean: number;
    five: number;
    day: number;
    category?: string;
    km?: number;
    geo_delta?: number;
    new_merchant?: number;
  };
  champion?: string;
  base?: number;
  reasons: Record<string, number>;
  label?: number;
  elapsed_ms: number;
  audit: { at: string; outcome: string; note: string }[];
  overflow: boolean;
};
export function id() {
  return crypto.randomUUID();
}
export async function call(path: string, body?: any, key = "") {
  const sid = (localStorage.sid ||= id());
  if (!pages) {
    const res = await fetch("/api/" + path, {
      method: body ? "POST" : "GET",
      headers: {
        "X-Session": sid,
        "Content-Type": "application/json",
        Authorization: "Bearer " + key,
      },
      body: body ? JSON.stringify(body) : undefined,
      cache: "no-store",
      signal: AbortSignal.timeout(20000),
    });
    if (!res.ok) {
      const detail = (await res.json().catch(() => ({}))).detail;
      throw Error(
        typeof detail === "string" ? detail : "Request failed · " + res.status,
      );
    }
    return res.json();
  }
  return navigator.locks.request(sid, () => local(path, sid, body));
}
function local(path: string, sid: string, body: any) {
  const rows: Decision[] = JSON.parse(localStorage.getItem(sid) || "[]");
  function score(p: Input, label?: number) {
    const start = performance.now();
    const old = rows.find((r) => r.event_id === p.event_id);
    if (old) {
      if (
        Object.keys(p).some(
          (k) => p[k as keyof Input] !== old[k as keyof Input],
        )
      )
        throw Error("ID conflict");
      return old;
    }
    const t = Date.parse(p.event_time),
      age = (r: Decision) => t - Date.parse(r.event_time);
    const prior = rows.filter((r) => r.demo_card_id === p.demo_card_id);
    if (prior.some((r) => age(r) < 0))
      throw Error("Advance the clock for this card");
    const past = prior.filter((r) => age(r) > 0),
      month = past.filter((r) => age(r) <= 2592000000);
    const mean = month.length
      ? month.reduce((s, r) => s + r.amount_cents, 0) / 100 / month.length
      : 50;
    const five = past.filter((r) => age(r) <= 300000).length;
    const reasons = {
      "Amount relative to history": Math.min(
        0.53,
        0.043 * (p.amount_cents / 100 / mean),
      ),
      "Rapid payments": Math.min(0.52, 0.18 * five),
      "Distant merchant": shops.indexOf(p.merchant_id) > 2 ? 0.31 : 0,
      "Unfamiliar merchant": past.some((r) => r.merchant_id === p.merchant_id)
        ? 0
        : 0.08,
      "Limited history": month.length ? 0 : 0.05,
    };
    const score = +Math.min(
      0.99,
      0.025 + Object.values(reasons).reduce((a, b) => a + b),
    ).toFixed(4);
    const overflow =
      score >= 0.4 &&
      score < 0.8 &&
      rows.filter(
        (r) =>
          r.action === "Review" &&
          r.event_time.slice(0, 10) === p.event_time.slice(0, 10),
      ).length >= 20;
    const row = {
      ...p,
      label,
      score,
      overflow,
      action: score >= 0.8 ? "Block" : score >= 0.4 ? "Review" : "Approve",
      features: {
        five,
        mean,
        day: past.filter((r) => age(r) <= 86400000).length,
      },
      reasons,
      elapsed_ms: performance.now() - start,
      audit: [],
    };
    rows.unshift(row);
    return row;
  }
  let result;
  if (path === "seed" && !rows.length)
    [
      [0, 0, 37, 0, 0],
      [130, 1, 8, 1, 0],
      [260, 2, 949, 0, 0],
      [390, 3, 736, 2, 1],
      [470, 0, 42, 0, 0],
      [510, 4, 285, 1, 1],
    ].forEach(([minute, m, a, c, l], i) =>
      score(
        {
          event_id: "00000000-0000-0000-0000-00000000000" + (i + 1),
          event_time: new Date(Date.UTC(2026, 0, 5, 8, minute)).toISOString(),
          amount_cents: a * 100,
          demo_card_id: cards[c],
          merchant_id: shops[m],
        },
        l,
      ),
    );
  if (path === "transactions") result = score(body);
  if (path === "reviews") {
    const r = rows.find((r) => r.event_id === body.event_id)!;
    if (r.audit.length !== body.version) throw Error("Refresh stale review");
    r.audit.push({ ...body, at: new Date().toISOString() });
    result = r;
  }
  if (path.startsWith("transactions?"))
    return rows.sort(
      (a, b) => Date.parse(b.event_time) - Date.parse(a.event_time),
    );
  localStorage.setItem(sid, JSON.stringify(rows));
  return result;
}
