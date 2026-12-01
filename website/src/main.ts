import "./style.css";
import { loadData, type Arm, type Cases, type StudyData } from "./data";
import { readPrefs, writePrefs } from "./prefs";
import { Playback, reducedMotion } from "./playback";
import { downloadJson } from "./export";
import { esc, gauge, pathPlot, strip, type Series } from "./charts";

const $ = <T extends HTMLElement>(sel: string) => document.querySelector<T>(sel)!;
const status = $("#status"), errorBox = $("#error"), app = $("#app");
const PREFS_KEY = "study003-bench";
const MAIN_ARMS = ["dfPO:paper", "dfPO:env_clip", "S-TRPO:default"];
const MORE_ARMS = ["dfPO:rate0", "S-TRPO:deterministic"];
const CLS: Record<string, string> = {
  "dfPO:paper": "a-paper", "dfPO:env_clip": "a-clip", "dfPO:proj_clip": "a-proj", "dfPO:rate0": "a-rate0",
  "S-TRPO:default": "a-strpo", "S-TRPO:deterministic": "a-det",
};
const BRACKET = `<svg class="bk" viewBox="0 0 14 12" width="14" height="12" aria-hidden="true" focusable="false"><path d="M4 1H1V11H4M10 1H13V11H10"/></svg>`;

interface Prefs { seed: number; index: number; a: string; b: string; more: boolean }
let data: StudyData, cases: Cases, arms: Map<string, Arm>;
let prefs: Prefs;
let step = 0;
let playback: Playback | null = null;
let wired = false;

const f3 = (v: number) => v.toFixed(3);
const f4 = (v: number) => v.toFixed(4);
const signed = (v: number) => (v >= 0 ? "+" : "-") + Math.abs(v).toFixed(3);
const meanOf = (xs: number[]) => xs.reduce((s, x) => s + x, 0) / xs.length;

function validPrefs(p: Prefs): Prefs {
  const d: Prefs = { seed: data.cohort_seeds[0], index: 0, a: "dfPO:paper", b: "dfPO:env_clip", more: false };
  const out = { ...d };
  if (data.cohort_seeds.includes(Number(p.seed))) out.seed = Number(p.seed);
  if (Number.isInteger(Number(p.index)) && Number(p.index) >= 0 && Number(p.index) < data.states_per_seed) out.index = Number(p.index);
  if (arms.has(p.a)) out.a = p.a;
  if (arms.has(p.b)) out.b = p.b;
  out.more = p.more === true;
  return out;
}

function savePrefs(): void { writePrefs(PREFS_KEY, prefs); }

function armLabel(arm: Arm): string {
  return `${arm.boxed ? BRACKET : ""}${esc(arm.label)}`;
}

// Saved example ------------------------------------------------------------
function exampleSeries(): Series[] {
  const ids = prefs.more ? [...MAIN_ARMS, ...MORE_ARMS] : MAIN_ARMS;
  return ids.map((id) => {
    const seeds = data.example.paths[id];
    const mean = seeds[0].map((_, i) => meanOf(seeds.map((p) => p[i])));
    return { id, label: arms.get(id)!.label, cls: CLS[id], mean, seeds, boxed: arms.get(id)!.boxed };
  });
}

function renderExample(): void {
  const plot = $("#example-plot");
  const width = Math.max(260, Math.floor(plot.clientWidth));
  const series = exampleSeries();
  plot.innerHTML = pathPlot(width, series, step, width >= 620);
  $("#example-key").innerHTML = series
    .map((s) => `<li data-arm="${s.id}"><svg class="sw" viewBox="0 0 28 10" width="28" height="10" aria-hidden="true" focusable="false"><path class="mean ${s.cls}" d="M1 5H27"/></svg><span>${armLabel(arms.get(s.id)!)}</span></li>`)
    .join("");
  const at = series.map((s) => `${s.label} ${f3(s.mean[step])}`).join("; ");
  $("#readout").textContent = `Step ${step} of ${data.steps}, mean over training seeds: ${at}.`;
  const g = $("#example-gauge");
  g.innerHTML = gauge(Math.max(240, Math.floor(g.clientWidth)), data.example.peaks);
  g.insertAdjacentHTML("beforeend", `<p class="muted small">dfPO carries its action from one step to the next. Largest |a| it reached on this state, by training seed (${data.arms[0].seeds.join(", ")}): ${data.example.peaks.map((p) => p.toFixed(2)).join(", ")}. The box allows |a| up to 1.</p>`);
  $("#toggle-more").setAttribute("aria-pressed", String(prefs.more));
  $("#toggle-more").textContent = prefs.more ? "Hide the two other arms" : "Show the two other arms";
}

function setupPlayback(): void {
  const frames = data.steps + 1;
  const play = $("#play"), pause = $("#pause") as HTMLButtonElement, reset = $("#reset"), state = $("#playstate"), row = $("#playback");
  const label: Record<string, string> = { playing: "Playing", paused: "Paused", done: "Done" };
  playback = new Playback(frames, 250, (i) => { step = i; renderExample(); }, (s) => {
    state.textContent = label[s];
    play.toggleAttribute("disabled", s === "playing");
    pause.disabled = s !== "playing";
  });
  const motionPath = () => {
    const reduce = reducedMotion.matches;
    for (const el of [row, play, pause, reset, state]) el.hidden = reduce;
    if (reduce) { playback?.pause(); step = data.steps; renderExample(); }
  };
  play.addEventListener("click", () => { if (step >= data.steps) playback!.jump(0); playback!.play(); });
  pause.addEventListener("click", () => playback!.pause());
  reset.addEventListener("click", () => { playback!.reset(); state.textContent = "Not started"; });
  reducedMotion.addEventListener("change", motionPath);
  state.textContent = "Not started";
  step = data.steps;
  motionPath();
}

// Case bench ---------------------------------------------------------------
function caseIndex(): number { return data.cohort_seeds.indexOf(prefs.seed) * data.states_per_seed + prefs.index; }

function armValues(arm: Arm, k: number) {
  return arm.seeds.map((s, j) => {
    const line = arm.variant_index * data.cohort_seeds.length * data.states_per_seed + k + 1;
    return { train_seed: s, terminal_cost: cases.term[k][arm.offset + j] / cases.scale, file: `${data.run}/eval/${arm.method}-s${s}.jsonl`, line };
  });
}

function comparison(k: number) {
  const A = arms.get(prefs.a)!, B = arms.get(prefs.b)!;
  const va = armValues(A, k), vb = armValues(B, k);
  const ma = meanOf(va.map((v) => v.terminal_cost)), mb = meanOf(vb.map((v) => v.terminal_cost));
  const paired = A.method === B.method && A.id !== B.id;
  const per = paired ? va.map((v, j) => ({ train_seed: v.train_seed, difference: Number((vb[j].terminal_cost - v.terminal_cost).toFixed(4)) })) : [];
  return { A, B, va, vb, ma, mb, paired, per };
}

function renderBench(): void {
  const k = caseIndex();
  const c = comparison(k);
  const start = cases.init[k] / cases.scale;
  $("#bench-seed").querySelectorAll("option").forEach((o) => { (o as HTMLOptionElement).selected = Number(o.value) === prefs.seed; });
  ($("#bench-index") as HTMLInputElement).value = String(prefs.index);
  ($("#arm-a") as HTMLSelectElement).value = prefs.a;
  ($("#arm-b") as HTMLSelectElement).value = prefs.b;
  $("#case-title").textContent = `Evaluation seed ${prefs.seed}, state ${prefs.index}, starting cost ${f3(start)}`;
  let text = `${c.B.label} minus ${c.A.label}: ${signed(c.mb - c.ma)} in mean terminal cost (${f3(c.mb)} against ${f3(c.ma)}).`;
  if (c.paired) {
    const higher = c.per.filter((d) => d.difference > 0).length;
    text += ` Paired over the ${c.per.length} shared training seeds, arm B is higher on ${higher} of ${c.per.length}.`;
  } else if (c.A.id === c.B.id) {
    text += " Both selections are the same arm.";
  } else {
    text += ` Not paired: ${c.A.method} and ${c.B.method} have separate training runs.`;
  }
  $("#compare-summary").textContent = text;
  const s = $("#strip");
  s.innerHTML = strip(Math.max(260, Math.floor(s.clientWidth)), [
    { label: `A: ${c.A.label}`, cls: CLS[c.A.id], values: c.va.map((v) => v.terminal_cost), mean: c.ma, square: c.A.method === "S-TRPO" },
    { label: `B: ${c.B.label}`, cls: CLS[c.B.id], values: c.vb.map((v) => v.terminal_cost), mean: c.mb, square: c.B.method === "S-TRPO" },
  ], start);
  const peaks = cases.peak[k].map((p) => p / cases.peak_scale);
  const g = $("#bench-gauge");
  g.innerHTML = gauge(Math.max(240, Math.floor(g.clientWidth)), peaks);
  const seeds = data.arms[0].seeds;
  $("#outside-note").textContent = `Largest |a| of the carried action, by training seed (${seeds.join(", ")}): ${peaks.map((p) => p.toFixed(2)).join(", ")}. Action entries outside the box, out of ${data.action_entries.toLocaleString("en-US")} per trajectory (64 values over ${data.steps} steps): ${cases.outside[k].join(", ")}.`;
  $("#rows-body").innerHTML = [...c.va.map((v) => [c.A, v] as const), ...(c.A.id === c.B.id ? [] : c.vb.map((v) => [c.B, v] as const))]
    .map(([arm, v]) => `<tr><td>${armLabel(arm)}</td><td>${v.train_seed}</td><td class="num">${f4(v.terminal_cost)}</td><td><code>${esc(v.file.split("/").pop()!)}:${v.line}</code></td></tr>`)
    .join("");
}

function exportCase(): void {
  const k = caseIndex();
  const c = comparison(k);
  const record = (arm: Arm, vals: ReturnType<typeof armValues>, mean: number) => ({ id: arm.id, label: arm.label, mean: Number(mean.toFixed(6)), values: vals });
  const files = [...new Set([...c.va, ...c.vb].map((v) => v.file))];
  const name = `case-seed${prefs.seed}-state${prefs.index}-${c.A.id.replace(/[^A-Za-z0-9]+/g, "_")}-vs-${c.B.id.replace(/[^A-Za-z0-9]+/g, "_")}.json`;
  downloadJson(name, {
    kind: "case-record",
    cases_sha256: data.cases_sha256,
    note: "Terminal costs are rounded to 4 decimals; tools/check_case_export.py compares them with the source rows.",
    case: { state_seed: prefs.seed, state_index: prefs.index, initial_cost: cases.init[k] / cases.scale },
    arms: c.A.id === c.B.id ? [record(c.A, c.va, c.ma)] : [record(c.A, c.va, c.ma), record(c.B, c.vb, c.mb)],
    comparison: { a: c.A.id, b: c.B.id, mean_difference: Number((c.mb - c.ma).toFixed(6)), paired: c.paired, per_seed: c.per },
    peak_carried_action: data.arms[0].seeds.map((s, j) => ({ train_seed: s, peak_abs: cases.peak[k][j] / cases.peak_scale, entries_outside_box: cases.outside[k][j], entries: data.action_entries })),
    sources: Object.fromEntries(files.map((f) => [f, data.sources[f]])),
  }, data, ["C28", "C1", "C2"]);
  $("#export-status").textContent = `Saved ${name}. Check it with python3 tools/check_case_export.py ${name}`;
}

function wire(): void {
  if (wired) return;
  wired = true;
  const seedSel = $("#bench-seed") as HTMLSelectElement;
  seedSel.innerHTML = data.cohort_seeds.map((s) => `<option value="${s}">${s}</option>`).join("");
  const armOpts = data.arms.map((a) => `<option value="${a.id}">${esc(a.label)}</option>`).join("");
  ($("#arm-a") as HTMLSelectElement).innerHTML = armOpts;
  ($("#arm-b") as HTMLSelectElement).innerHTML = armOpts;
  const idx = $("#bench-index") as HTMLInputElement;
  idx.max = String(data.states_per_seed - 1);
  const update = () => { savePrefs(); renderBench(); };
  seedSel.addEventListener("change", () => { prefs.seed = Number(seedSel.value); update(); });
  const setIndex = (v: number) => { prefs.index = Math.min(data.states_per_seed - 1, Math.max(0, Math.round(v))); update(); };
  idx.addEventListener("change", () => { if (idx.value !== "" && Number.isFinite(Number(idx.value))) setIndex(Number(idx.value)); else renderBench(); });
  $("#bench-prev").addEventListener("click", () => setIndex(prefs.index - 1));
  $("#bench-next").addEventListener("click", () => setIndex(prefs.index + 1));
  $("#arm-a").addEventListener("change", (e) => { prefs.a = (e.target as HTMLSelectElement).value; update(); });
  $("#arm-b").addEventListener("change", (e) => { prefs.b = (e.target as HTMLSelectElement).value; update(); });
  $("#bench-form").addEventListener("submit", (e) => e.preventDefault());
  $("#export").addEventListener("click", exportCase);
  $("#toggle-more").addEventListener("click", () => { prefs.more = !prefs.more; savePrefs(); renderExample(); });
  $("#open-bench").addEventListener("click", () => { ($("#bench") as HTMLDetailsElement).open = true; });
  setupPlayback();
  let frame = 0;
  new ResizeObserver(() => { cancelAnimationFrame(frame); frame = requestAnimationFrame(() => { renderExample(); renderBench(); }); }).observe(app);
}

function render(): void {
  arms = new Map(data.arms.map((a) => [a.id, a]));
  prefs = validPrefs(readPrefs<Prefs>(PREFS_KEY, { seed: data.cohort_seeds[0], index: 0, a: "dfPO:paper", b: "dfPO:env_clip", more: false }));
  $("#bench-ui").hidden = false;
  $("#bench-wait").hidden = true;
  wire();
  renderExample();
  renderBench();
}

async function start(): Promise<void> {
  status.classList.remove("sr-only");
  status.setAttribute("aria-busy", "true");
  status.textContent = "Loading saved results";
  errorBox.hidden = true;
  try {
    ({ data, cases } = await loadData());
    render();
    app.setAttribute("data-ready", "");
    status.setAttribute("aria-busy", "false");
    // The readout under the chart is a polite live region that announces the loaded values, so this line empties.
    status.textContent = "";
    status.classList.add("sr-only");
  } catch {
    status.setAttribute("aria-busy", "false");
    status.textContent = "";
    errorBox.hidden = false;
  }
}

$("#retry").addEventListener("click", () => void start());
// Fetch after the page has painted, so the reading text never waits on the 2,000-state file.
if (document.readyState === "complete") void start();
else window.addEventListener("load", () => void start(), { once: true });
