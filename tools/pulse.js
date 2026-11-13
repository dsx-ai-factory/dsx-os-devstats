#!/usr/bin/env node
// Writes pulse.json (headline numbers) and pulse.svg (a card of them) from site/data.json, using the same
// calculation as the dashboard (site/stats.js). The card shows the last 30 days unless --window says otherwise.
// Usage: node tools/pulse.js [data.json] [output dir] [--window all|last_7_days|last_30_days]
const fs = require("fs");
const path = require("path");
const DevStats = require("../site/stats.js");

const esc = s => String(s).replace(/[&<>"]/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));

function pulse(d) {
  const { first, windows } = DevStats.days(d), rows = d.activity.rows, out = { generated: d.generated, as_of: d.activity.as_of || null, since: first, repos: d.repos.map(r => r.name), windows: {} };
  for (const [name, win] of Object.entries(windows)) {
    const R = DevStats.compute(d, rows, win, null), prev = DevStats.previous(win);
    out.windows[name] = { ...win, ...DevStats.kpis(d, R, null), top_external_companies: DevStats.topCompanies(R, 5), previous: null };
    if (name !== "all" && prev.from >= first) out.windows[name].previous = { ...prev, ...DevStats.kpis(d, DevStats.compute(d, rows, prev, null), null) };  // only if it has a full period of data
  }
  return out;
}

const REPO_URL = "https://github.com/dsx-ai-factory/dsx-os-devstats";
const W = 680, PAD = 24, BAR = W - 2 * PAD, MUTED = "#656d76";
const COLOR = { nv: "#76b900", ext: "#2563eb", una: "#d97706", prs: "#7c3aed", issues: "#0d9488", pr_comments: "#0ea5e9", issue_comments: "#e11d48" };
const UP = "#1a7f37", DOWN = "#cf222e";
const n0 = v => v.toLocaleString("en-US"), pct = (v, total) => total ? Math.round(100 * v / total) : 0;

// Repo names as up to two lines of text, ending in "+N more" when they do not all fit.
function repoLines(names, perLine = Math.floor(BAR / 6.6)) {
  const lines = [""];
  for (let i = 0; i < names.length; i++) {
    const cur = lines[lines.length - 1], add = (cur ? ", " : "") + names[i];
    const limit = lines.length < 2 || i === names.length - 1 ? perLine : perLine - 12;  // leave room for ", +NN more"
    if (cur.length + add.length <= limit) lines[lines.length - 1] += add;
    else if (lines.length < 2) lines.push(names[i]);
    else { lines[1] += `, +${names.length - i} more`; break; }
  }
  return lines;
}

// A headline number with its label, a stacked bar and a legend. `parts` are [label, value, colour].
function row(y, big, label, parts, total, note = "", delta = "") {
  const live = parts.filter(([, v]) => v > 0);
  let x = PAD, bar = "";
  for (const [l, v, c] of live) { const w = BAR * v / total; bar += `<rect x="${x.toFixed(1)}" y="${y + 10}" width="${w.toFixed(1)}" height="14" fill="${c}"><title>${esc(l)}: ${n0(v)}</title></rect>`; x += w; }
  const legend = parts.map(([l, v, c], i) => `<tspan${i ? ' dx="16"' : ""} fill="${c}">■</tspan> ${esc(l)} ${n0(v)} (${pct(v, total)}%)`).join("");
  return `<text x="${PAD}" y="${y}"><tspan font-size="26" font-weight="700" fill="#1f2328">${esc(big)}</tspan><tspan dx="8" font-size="15" fill="#1f2328">${esc(label)}</tspan></text>
<clipPath id="c${y}"><rect x="${PAD}" y="${y + 10}" width="${BAR}" height="14" rx="3"/></clipPath><g clip-path="url(#c${y})">${bar}</g>
<text x="${PAD}" y="${y + 42}" font-size="11.5" fill="${MUTED}">${note ? esc(note) + " " : ""}${legend}</text>${delta ? `
<text x="${W - PAD}" y="${y}" text-anchor="end" font-size="11.5" fill="${MUTED}">${delta}</text>` : ""}`;
}

const WINDOW_NAMES = { all: "All time", last_7_days: "Last 7 days", last_30_days: "Last 30 days" };
const span = (a, b) => Math.round((Date.parse(b) - Date.parse(a)) / 864e5) + 1;

// "▲ 12%" in green, "▼ 5%" in red, "– 0%" in grey, for a change from `prev` to `cur`.
const arrow = (diff, text) => `<tspan fill="${diff > 0 ? UP : diff < 0 ? DOWN : MUTED}">${diff > 0 ? "▲" : diff < 0 ? "▼" : "–"} ${text}</tspan>`;
function trend(cur, prev, days) {
  if (!prev) return cur ? `<tspan fill="${MUTED}">no activity in the previous ${days} days</tspan>` : "";
  const pc = Math.round(100 * (cur - prev) / prev);
  return arrow(pc, `${Math.abs(pc)}%`) + `<tspan fill="${MUTED}"> vs previous ${days} days</tspan>`;
}

// The top external companies as small bars: name, bar, contributions.
const clip = (s, n) => s.length > n ? s.slice(0, n - 1) + "…" : s;
function topCompanies(y, list) {
  const max = list[0].contributions, x0 = PAD + 236, full = BAR - 236 - 56;
  return `<text x="${PAD}" y="${y}" font-size="15" fill="#1f2328">Top external companies<tspan dx="8" font-size="11.5" fill="${MUTED}">by contributions</tspan></text>` + list.map((c, i) => {
    const ty = y + 14 + i * 22, w = Math.max(2, full * c.contributions / max);
    return `<text x="${PAD}" y="${ty + 10}" font-size="12" fill="#1f2328">${esc(clip(c.company, 32))}</text><rect x="${x0}" y="${ty}" width="${w.toFixed(1)}" height="12" rx="2" fill="${COLOR.ext}"><title>${esc(c.company)}: ${n0(c.contributions)} contributions, ${c.contributors} ${c.contributors === 1 ? "person" : "people"}</title></rect><text x="${(x0 + w + 8).toFixed(1)}" y="${ty + 10}" font-size="11.5" fill="${MUTED}">${n0(c.contributions)}</text>`;
  }).join("\n");
}

function card(p, window = "last_30_days") {
  const k = p.windows[window], t = k.types, ext = k.external_contributors, lines = repoLines(p.repos);
  const top = k.top_external_companies, prev = k.previous, days = span(k.from, k.to), y1 = 98, off = lines.length < 2 ? -16 : 0, height = 444 + off + (top.length ? 52 + top.length * 22 : 0), names = lines.map((l, i) => `<text x="${PAD}" y="${y1 + 20 + i * 16}" font-size="12" fill="${MUTED}">${esc(l)}</text>`).join("");
  const rows = [
    row(184 + off, n0(k.contributions), "contributions", [["PRs", t.prs, COLOR.prs], ["Issues", t.issues, COLOR.issues], ["PR comments", t.pr_comments, COLOR.pr_comments], ["Issue comments", t.issue_comments, COLOR.issue_comments]], k.contributions, "", prev ? trend(k.contributions, prev.contributions, days) : ""),
    row(274 + off, n0(k.contributors), "contributors", [["NVIDIA", k.nvidia, COLOR.nv], ["External", ext, COLOR.ext]], k.contributors, "", prev ? trend(k.contributors, prev.contributors, days) + `<tspan fill="${MUTED}"> · external share </tspan>` + arrow(k.external_share_pct - prev.external_share_pct, `${Math.abs(k.external_share_pct - prev.external_share_pct)} pts`) + `<tspan fill="${MUTED}"> (${prev.external_share_pct}% → ${k.external_share_pct}%)</tspan>` : ""),
    row(364 + off, n0(k.external_companies), "external companies", [["With a company", k.with_company, COLOR.ext], ["Unaffiliated", k.no_company, COLOR.una]], ext, `Of ${n0(ext)} external contributors:`, prev ? trend(k.external_companies, prev.external_companies, days) : ""),
  ];
  return `<svg xmlns="http://www.w3.org/2000/svg" width="${W}" height="${height}" viewBox="0 0 ${W} ${height}" font-family="-apple-system,Segoe UI,Helvetica,Arial,sans-serif">
<title>DSX OS DevStats</title><rect x=".5" y=".5" width="${W - 1}" height="${height - 1}" rx="8" fill="#fff" stroke="#d0d7de"/><rect x="1" y="1" width="${W - 2}" height="6" rx="3" fill="${COLOR.nv}"/>
<text x="${PAD}" y="40" font-size="18" font-weight="700" fill="#1f2328">DSX OS DevStats</text>
<text x="${PAD}" y="58" font-size="12" fill="${MUTED}">${esc(WINDOW_NAMES[window])}: ${esc(k.from)} to ${esc(k.to)} (${span(k.from, k.to)} days) · refreshed ${esc(p.generated.slice(0, 10))}</text>
<text x="${PAD}" y="${y1}"><tspan font-size="26" font-weight="700" fill="#1f2328">${n0(k.repositories)}</tspan><tspan dx="8" font-size="15" fill="#1f2328">repositories</tspan></text>
${names}
${rows.join("\n")}
${top.length ? topCompanies(450 + off, top) : ""}
<a href="${REPO_URL}"><text x="${PAD}" y="${height - 14}" font-size="11" fill="${MUTED}">Generated by DSX OS DevStats · ${REPO_URL.replace("https://", "")}</text></a>
</svg>
`;
}

if (require.main === module) {
  const args = process.argv.slice(2), i = args.indexOf("--window"), window = i < 0 ? "last_30_days" : args.splice(i, 2)[1];
  if (!WINDOW_NAMES[window]) { console.error(`error: --window must be one of ${Object.keys(WINDOW_NAMES).join(", ")}`); process.exit(2); }
  const [input = "site/data.json", dir = "site"] = args;
  const p = pulse(JSON.parse(fs.readFileSync(input, "utf8")));
  fs.writeFileSync(path.join(dir, "pulse.json"), JSON.stringify(p, null, 1) + "\n");
  fs.writeFileSync(path.join(dir, "pulse.svg"), card(p, window));
  const k = p.windows[window];
  console.log(`pulse (${WINDOW_NAMES[window].toLowerCase()}): ${k.contributors} contributors (${k.external_contributors} external), ${k.external_companies} external companies -> ${dir}/pulse.json, pulse.svg`);
}
module.exports = { pulse, card, repoLines };
