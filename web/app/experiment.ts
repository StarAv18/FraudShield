// Binary logistic gradient boosting on quantized columns. No card IDs enter training.
type Tree = number | { j: number; k: number; left: Tree; right: Tree };
export type Data = {
  x: Uint8Array[];
  y: Uint8Array;
  t: Uint32Array;
  n: number;
};
const sigmoid = (z: number) => 1 / (1 + Math.exp(-z));
const left = (j: number, value: number, k: number) =>
  j === 1 ? value === k : value <= k;
function predict(node: Tree, x: Uint8Array[], i: number): number {
  while (typeof node !== "number")
    node = left(node.j, x[node.j][i], node.k) ? node.left : node.right;
  return node;
}
function grow(
  ids: Uint32Array,
  x: Uint8Array[],
  grad: Float32Array,
  hess: Float32Array,
  depth: number,
): Tree {
  let g = 0,
    h = 0;
  for (const i of ids) {
    g += grad[i];
    h += hess[i];
  }
  const leaf = 0.17 * Math.max(-3, Math.min(3, g / (h + 1)));
  if (depth === 0 || ids.length < 24 || h < 1) return leaf;
  let gain = 0.15,
    j = -1,
    k = 0;
  for (let f = 0; f < x.length; f++) {
    const a = new Float64Array(256),
      b = new Float64Array(256);
    for (const i of ids) {
      const bin = x[f][i];
      a[bin] += grad[i];
      b[bin] += hess[i];
    }
    let u = 0,
      v = 0;
    for (let cut = 0; cut < 256; cut++) {
      if (f === 1) {
        u = 0;
        v = 0;
      }
      if (!b[cut]) continue;
      u += a[cut];
      v += b[cut];
      if (v < 0.5 || h - v < 0.5) continue;
      const delta =
        (u * u) / (v + 1) + (g - u) ** 2 / (h - v + 1) - (g * g) / (h + 1);
      if (delta > gain) {
        gain = delta;
        j = f;
        k = cut;
      }
    }
  }
  if (j === -1) return leaf;
  let mid = 0;
  for (let p = 0; p < ids.length; p++)
    if (left(j, x[j][ids[p]], k)) {
      const tmp = ids[mid];
      ids[mid++] = ids[p];
      ids[p] = tmp;
    }
  return {
    j,
    k,
    left: grow(ids.subarray(0, mid), x, grad, hess, depth - 1),
    right: grow(ids.subarray(mid), x, grad, hess, depth - 1),
  };
}
function requireClasses(y: Uint8Array) {
  if (!y.includes(1) || !y.includes(0))
    throw Error("Each time window must contain both classes.");
}
export function fit(data: Data, progress: (msg: string) => void) {
  const { x, y, n, t } = data;
  let end = Math.floor(n * 0.8);
  while (end > 0 && t[end] === t[end - 1]) end--;
  if (end < 100) throw Error("Not enough earlier transactions.");
  requireClasses(y.subarray(0, end));
  requireClasses(y.subarray(end, n));
  const rate = y.subarray(0, end).reduce((s, v) => s + v, 0) / end;
  const base = Math.log(rate / (1 - rate));
  const scores = new Float64Array(n).fill(base),
    grad = new Float32Array(end),
    hess = new Float32Array(end);
  const trees: Tree[] = [];
  let seed = 73;
  const sample = new Uint32Array(end);
  for (let iter = 0; iter < 52; iter++) {
    if (iter % 4 === 0) progress("Fitting tree " + (iter + 1) + " of 52");
    let m = 0;
    for (let i = 0; i < end; i++) {
      seed = (Math.imul(seed, 1664525) + 1013904223) >>> 0;
      if (seed / 4294967296 > 220000 / end) continue;
      sample[m++] = i;
      const p = sigmoid(scores[i]);
      grad[i] = y[i] - p;
      hess[i] = p * (1 - p);
    }
    const tree = grow(sample.subarray(0, m), x, grad, hess, 6);
    trees.push(tree);
    for (let i = 0; i < n; i++) scores[i] += predict(tree, x, i);
  }
  const order = Uint32Array.from({ length: n - end }, (_, i) => i + end).sort(
    (a, b) => scores[b] - scores[a],
  );
  let tp = 0,
    fp = 0,
    best = -1,
    threshold = 0;
  const positives = y.subarray(end, n).reduce((s, v) => s + v, 0);
  for (let j = 0; j < order.length; j++) {
    const i = order[j];
    if (y[i]) tp++;
    else fp++;
    if (scores[i] === scores[order[j + 1]]) continue;
    const f1 = (2 * tp) / (positives + tp + fp);
    if (f1 > best) {
      best = f1;
      threshold = scores[i];
    }
  }
  return {
    trees,
    base,
    threshold,
    fitRows: end,
    validationRows: n - end,
    validationF1: best,
  };
}
export function evaluate(model: ReturnType<typeof fit>, data: Data) {
  const { x, y, n } = data;
  requireClasses(y.subarray(0, n));
  let tp = 0,
    tn = 0,
    fp = 0,
    fn = 0;
  const scores = new Float64Array(n);
  for (let i = 0; i < n; i++) {
    let s = model.base;
    for (const tree of model.trees) s += predict(tree, x, i);
    scores[i] = s;
    if (s >= model.threshold) {
      if (y[i]) tp++;
      else fp++;
    } else if (y[i]) fn++;
    else tn++;
  }
  const order = Uint32Array.from({ length: n }, (_, i) => i).sort(
    (a, b) => scores[b] - scores[a],
  );
  let hits = 0,
    last = 0,
    ap = 0;
  for (let j = 0; j < n; j++) {
    hits += y[order[j]];
    if (scores[order[j]] !== scores[order[j + 1]]) {
      ap += (((hits - last) / (tp + fn)) * hits) / (j + 1);
      last = hits;
    }
  }
  return {
    version: "Sparkov browser GBT v1",
    fit: model.fitRows,
    validation: model.validationRows,
    validationF1: model.validationF1,
    threshold: sigmoid(model.threshold),
    test: n,
    tp,
    tn,
    fp,
    fn,
    accuracy: (tp + tn) / n,
    baseline: (tn + fp) / n,
    precision: tp + fp ? tp / (tp + fp) : null,
    recall: tp / (tp + fn),
    f1: (2 * tp) / (2 * tp + fp + fn),
    averagePrecision: ap,
  };
}
