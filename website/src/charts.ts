// Small SVG builders for the three figures. Colours come from CSS classes, never from SVG attributes.
export const esc = (s: string): string => s.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");

export function niceTicks(lo: number, hi: number, target = 5): number[] {
  const span = Math.max(hi - lo, 1e-9);
  const raw = span / target;
  const mag = 10 ** Math.floor(Math.log10(raw));
  const step = [1, 2, 2.5, 5, 10].map((m) => m * mag).find((s) => s >= raw) ?? 10 * mag;
  const out: number[] = [];
  for (let v = Math.ceil(lo / step) * step; v <= hi + 1e-9; v += step) out.push(Math.round(v / step) * step);
  return out;
}

const decimals = (ticks: number[]): number => {
  const step = ticks.length > 1 ? ticks[1] - ticks[0] : 1;
  return step >= 1 ? 0 : step >= 0.1 ? 1 : 2;
};

export interface Series { id: string; label: string; cls: string; mean: number[]; seeds: number[][]; boxed: boolean }

export function remPx(): number {
  return parseFloat(getComputedStyle(document.documentElement).fontSize) || 16;
}

// Labels follow the reader's text size but stay small enough to fit inside a narrow figure.
const labelSize = (width: number): number => Math.max(11, Math.min(0.8125 * remPx(), width / 24));

const SVG_NS = "http://www.w3.org/2000/svg";

// Measured in a hidden SVG with the same class, so the width comes from the font the page renders with.
function endLabelWidths(labels: string[], fs: number): number[] {
  const svg = document.createElementNS(SVG_NS, "svg");
  svg.setAttribute("aria-hidden", "true");
  svg.style.cssText = "position:absolute;left:0;top:0;width:1px;height:1px;overflow:hidden;visibility:hidden";
  const texts = labels.map((label) => {
    const t = document.createElementNS(SVG_NS, "text");
    t.setAttribute("class", "end");
    t.setAttribute("font-size", String(fs));
    t.textContent = label;
    return svg.appendChild(t);
  });
  document.body.appendChild(svg);
  const widths = texts.map((t) => t.getComputedTextLength());
  svg.remove();
  return widths;
}

export function pathPlot(width: number, series: Series[], cursor: number, wideLabels: boolean): string {
  const fs = labelSize(width);
  const height = Math.round(Math.min(440, Math.max(240, width * 0.52)));
  const left = Math.round(fs * 3.6);
  // The right margin holds the longest end label. If that would leave the lines under a quarter of the
  // figure, the end labels are dropped and the key under the chart names the arms.
  const labelRoom = wideLabels ? Math.ceil(Math.max(...endLabelWidths(series.map((s) => s.label), fs)) + 10 + fs * 0.4) : 0;
  const endLabels = wideLabels && width - left - labelRoom >= width / 4;
  const m = { l: left, r: endLabels ? labelRoom : 12, t: Math.round(fs * 2), b: Math.round(fs * 3) };
  const steps = series[0].mean.length - 1;
  const all = series.flatMap((s) => s.seeds.flat());
  const yt = niceTicks(Math.min(...all), Math.max(...all), 5);
  const y0 = Math.min(yt[0], Math.min(...all)), y1 = Math.max(yt[yt.length - 1], Math.max(...all));
  const X = (i: number) => m.l + (i / steps) * (width - m.l - m.r);
  const Y = (v: number) => m.t + (1 - (v - y0) / (y1 - y0)) * (height - m.t - m.b);
  const dp = decimals(yt);
  const line = (vals: number[]) => vals.map((v, i) => `${i ? "L" : "M"}${X(i).toFixed(1)},${Y(v).toFixed(1)}`).join("");
  let svg = `<svg viewBox="0 0 ${width} ${height}" width="${width}" height="${height}" aria-hidden="true" focusable="false">`;
  for (const t of yt) svg += `<line class="grid" x1="${m.l}" x2="${width - m.r}" y1="${Y(t)}" y2="${Y(t)}"/><text class="tick" x="${m.l - 8}" y="${Y(t) + fs * 0.35}" text-anchor="end" font-size="${fs}">${t.toFixed(dp)}</text>`;
  for (const i of [0, 5, 10, 15, 20].filter((i) => i <= steps)) svg += `<text class="tick" x="${X(i)}" y="${height - m.b + fs * 1.4}" text-anchor="middle" font-size="${fs}">${i}</text>`;
  svg += `<text class="axis" x="${width - m.r}" y="${height - 4}" text-anchor="end" font-size="${fs}">Step</text>`;
  svg += `<text class="axis" x="4" y="${fs}" font-size="${fs}">Cost F, lower is better</text>`;
  svg += `<line class="cursor" x1="${X(cursor)}" x2="${X(cursor)}" y1="${m.t}" y2="${height - m.b}"/>`;
  for (const s of series) for (const p of s.seeds) svg += `<path class="seed ${s.cls}" d="${line(p)}"/>`;
  for (const s of series) svg += `<path class="mean ${s.cls}" d="${line(s.mean)}"/>`;
  for (const s of series) svg += `<circle class="dot ${s.cls}" cx="${X(cursor)}" cy="${Y(s.mean[cursor])}" r="${fs * 0.36}"/>`;
  if (endLabels) {
    const ends = series.map((s) => ({ s, y: Y(s.mean[steps]) })).sort((a, b) => a.y - b.y);
    for (let i = 1; i < ends.length; i++) if (ends[i].y - ends[i - 1].y < fs * 1.25) ends[i].y = ends[i - 1].y + fs * 1.25;
    for (const e of ends) svg += `<text class="end ${e.s.cls}" x="${X(steps) + 10}" y="${e.y + fs * 0.35}" font-size="${fs}">${esc(e.s.label)}</text>`;
  }
  return svg + "</svg>";
}

export function gauge(width: number, peaks: number[]): string {
  const fs = labelSize(width);
  const top = Math.round(fs * 1.6), h = Math.round(fs * 2.2), height = top + h + Math.round(fs * 2.4);
  const max = Math.max(2, Math.ceil(Math.max(...peaks) + 0.25));
  const l = 12, r = 16;
  const X = (v: number) => l + (v / max) * (width - l - r);
  let svg = `<svg viewBox="0 0 ${width} ${height}" width="${width}" height="${height}" aria-hidden="true" focusable="false">`;
  svg += `<rect class="band" x="${X(0)}" y="${top}" width="${X(1) - X(0)}" height="${h}"/>`;
  const br = (x: number, dir: number) => `<path class="bracket" d="M${x + dir * 6},${top - 2}H${x}V${top + h + 2}H${x + dir * 6}"/>`;
  svg += br(X(0), 1) + br(X(1), -1);
  svg += `<text class="band-label" x="${X(0.5)}" y="${top - fs * 0.5}" text-anchor="middle" font-size="${fs}">box</text>`;
  svg += `<line class="axis-line" x1="${X(0)}" x2="${X(max)}" y1="${top + h + 6}" y2="${top + h + 6}"/>`;
  const every = max > 8 ? 2 : 1;
  for (let v = 0; v <= max; v += every) svg += `<text class="tick" x="${X(v)}" y="${top + h + 6 + fs * 1.3}" text-anchor="middle" font-size="${fs}">${v}</text>`;
  for (const p of peaks) svg += `<line class="peak" x1="${X(p)}" x2="${X(p)}" y1="${top - 4}" y2="${top + h + 4}"/>`;
  return svg + "</svg>";
}

export interface StripRow { label: string; cls: string; values: number[]; mean: number; square: boolean }

export function strip(width: number, rows: StripRow[], start: number): string {
  const fs = labelSize(width);
  const rowH = Math.round(fs * 3.8), top = Math.round(fs * 1.8);
  const height = top + rows.length * rowH + Math.round(fs * 2.6);
  const vals = rows.flatMap((r) => r.values).concat(start);
  const xt = niceTicks(Math.min(...vals), Math.max(...vals), width < 480 ? 3 : 5);
  const x0 = Math.min(xt[0], Math.min(...vals)), x1 = Math.max(xt[xt.length - 1], Math.max(...vals));
  const l = 12, r = 12;
  const X = (v: number) => l + ((v - x0) / Math.max(x1 - x0, 1e-9)) * (width - l - r);
  const dp = decimals(xt);
  let svg = `<svg viewBox="0 0 ${width} ${height}" width="${width}" height="${height}" aria-hidden="true" focusable="false">`;
  const base = top + rows.length * rowH;
  for (const t of xt) svg += `<line class="grid" x1="${X(t)}" x2="${X(t)}" y1="${top - 4}" y2="${base}"/><text class="tick" x="${X(t)}" y="${base + fs * 1.4}" text-anchor="middle" font-size="${fs}">${t.toFixed(dp)}</text>`;
  svg += `<line class="start" x1="${X(start)}" x2="${X(start)}" y1="${top - 8}" y2="${base}"/>`;
  svg += `<text class="axis" x="${Math.min(X(start), width - fs * 3)}" y="${top - fs * 0.7}" text-anchor="middle" font-size="${fs}">start</text>`;
  rows.forEach((row, k) => {
    const cy = top + k * rowH + rowH * 0.66;
    svg += `<text class="row-label" x="${l}" y="${top + k * rowH + fs * 0.9}" font-size="${fs}">${esc(row.label)}</text>`;
    for (const v of row.values) {
      svg += row.square
        ? `<rect class="mark ${row.cls}" x="${X(v) - fs * 0.32}" y="${cy - fs * 0.32}" width="${fs * 0.64}" height="${fs * 0.64}"/>`
        : `<circle class="mark ${row.cls}" cx="${X(v)}" cy="${cy}" r="${fs * 0.34}"/>`;
    }
    svg += `<line class="mean-tick ${row.cls}" x1="${X(row.mean)}" x2="${X(row.mean)}" y1="${cy - fs * 0.8}" y2="${cy + fs * 0.8}"/>`;
  });
  return svg + "</svg>";
}
