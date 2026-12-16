import { Unzip, UnzipInflate } from "fflate";
import Papa from "papaparse";
import { Data, fit, evaluate } from "./experiment";
const progress = (message: string) => self.postMessage({ message });
const cats = new Map<string, number>(),
  ids = new Set<string>();
const history = new Map<
  string,
  { times: number[]; sum: number; amounts: number[] }
>();
let previous = 0;
const quant = (v: number) => Math.min(255, Math.floor(v));
async function read(zip: File, name: string): Promise<Data> {
  progress("Reading " + name + " on this device");
  const max = name === "fraudTrain.csv" ? 1500000 : 700000;
  const x = Array.from({ length: 8 }, () => new Uint8Array(max)),
    t = new Uint32Array(max),
    y = new Uint8Array(max);
  let n = 0,
    found = false,
    done = false,
    total = 0,
    cols: number[] = [];
  let pending: (() => void)[] = [];
  const cutoff = previous;
  // The original train file restarts 28 February 2019. Sort each
  // contiguous day stably before computing history, then enforce order.
  let day = "";
  const batch: string[][] = [];
  function flush() {
    const col = cols[1];
    batch.sort((a, b) => (a[col] < b[col] ? -1 : a[col] > b[col] ? 1 : 0));
    for (const row of batch) consume(row);
    batch.length = 0;
  }
  function parse(csv: string) {
    const result = Papa.parse<string[]>(csv, {
      skipEmptyLines: true,
      delimiter: ",",
      newline: "\n",
    });
    if (result.errors.length) throw Error("Malformed CSV in " + name);
    for (const row of result.data) {
      if (!cols.length) {
        cols =
          "trans_num trans_date_trans_time amt category cc_num lat long merch_lat merch_long is_fraud"
            .split(" ")
            .map((key) => row.indexOf(key));
        if (cols.includes(-1))
          throw Error("Expected Sparkov columns in " + name);
        continue;
      }
      const dateKey = row[cols[1]]?.slice(0, 10);
      if (!dateKey) throw Error("Missing date");
      if (day !== dateKey) flush();
      day = dateKey;
      if (batch.length >= 50000) throw Error("Too many records per day");
      batch.push(row);
    }
  }
  function consume(row: string[]) {
    if (n >= max || cols.some((i) => !row[i]?.trim()))
      throw Error("Missing values or too many rows in " + name);
    const [id, date, amount, cat, card, lat, lon, mlat, mlon, label] = cols.map(
      (i) => row[i],
    );
    const time = Date.parse(date.replace(" ", "T") + "Z") / 1000;
    if (
      !Number.isFinite(time) ||
      time <= cutoff ||
      time < previous ||
      time > 4294967295
    )
      throw Error(
        "Dates must be valid, ordered and strictly separated between files.",
      );
    if (ids.has(id)) throw Error("Duplicate transaction identifier.");
    ids.add(id);
    if (
      !["0", "1"].includes(label) ||
      !Number.isFinite(+amount) ||
      +amount <= 0 ||
      ![lat, mlat].every((v) => Math.abs(+v) <= 90) ||
      ![lon, mlon].every((v) => Math.abs(+v) <= 180)
    )
      throw Error("Invalid values in " + name);
    if (time !== previous) {
      for (const update of pending) update();
      pending = [];
    }
    previous = time;
    if (!cats.has(cat) && !cutoff) cats.set(cat, cats.size + 1);
    if (cats.size > 254) throw Error("Too many categories.");
    const h = history.get(card) || { times: [], amounts: [], sum: 0 };
    history.set(card, h);
    while (h.times.length && h.times[0] < time - 2592000) {
      h.times.shift();
      h.sum -= h.amounts.shift()!;
    }
    const len = h.times.length;
    let recent = 0;
    while (recent < len && h.times[len - 1 - recent] >= time - 86400) recent++;
    const r = Math.PI / 180;
    const distance = Math.hypot(
      (+mlat - +lat) * 111,
      (+mlon - +lon) * 111 * Math.cos(+lat * r),
    );
    x[0][n] = quant(Math.log1p(+amount) * 25);
    x[1][n] = cats.get(cat) || 0;
    x[2][n] = Math.floor(time / 3600) % 24;
    x[3][n] = quant(distance);
    x[4][n] = quant(recent);
    x[5][n] = len ? quant(Math.log1p(time - h.times[len - 1]) * 15) : 255;
    x[6][n] = len
      ? quant(Math.log1p((+amount * len) / Math.max(0.01, h.sum)) * 40)
      : 255;
    x[7][n] = len ? quant(Math.log1p(h.sum / len) * 25) : 255;
    t[n] = time;
    y[n++] = +label;
    pending.push(() => {
      h.times.push(time);
      h.amounts.push(+amount);
      h.sum += +amount;
    });
  }
  let invalid: unknown;
  const archive = new Unzip((entry) => {
    if (entry.name.split("/").pop() !== name) return;
    if (found) throw Error("Duplicate " + name);
    found = true;
    const decoder = new TextDecoder("utf-8", { fatal: true });
    let tail = "";
    entry.ondata = (err, bytes, final) => {
      if (invalid) return;
      try {
        if (err) throw Error("Cannot decompress " + name);
        total += bytes.length;
        if (total > 650000000) throw Error("CSV size limit exceeded.");
        const text = tail + decoder.decode(bytes, { stream: !final });
        const split = final ? text.length : text.lastIndexOf("\n") + 1;
        tail = text.slice(split);
        if (tail.length > 65536) throw Error("Invalid CSV line.");
        if (split) parse(text.slice(0, split).replace(/\r\n/g, "\n"));
        if (final) done = true;
      } catch (e) {
        invalid = e;
      }
    };
    entry.start();
  });
  archive.register(UnzipInflate);
  for (let pos = 0; pos < zip.size && !done; pos += 65536) {
    const bytes = await zip.slice(pos, pos + 65536).arrayBuffer();
    archive.push(new Uint8Array(bytes), pos + 65536 >= zip.size);
    if (invalid) throw invalid;
  }
  flush();
  for (const update of pending) update();
  if (!done || !n) throw Error("Expected " + name + " inside the ZIP.");
  return { x, t, y, n };
}
self.onmessage = async ({ data }: MessageEvent<File>) => {
  try {
    if (data.size > 300 * 1024 * 1024) throw Error("ZIP limit is 300 MiB.");
    const model = fit(await read(data, "fraudTrain.csv"), progress);
    const test = await read(data, "fraudTest.csv");
    progress("Evaluating the frozen threshold");
    self.postMessage({ result: evaluate(model, test) });
  } catch (e) {
    self.postMessage({
      error: e instanceof Error ? e.message : "Invalid archive",
    });
  }
};
