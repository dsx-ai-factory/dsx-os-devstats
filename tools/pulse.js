#!/usr/bin/env node
// SPDX-FileCopyrightText: Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
// SPDX-License-Identifier: Apache-2.0
// Writes pulse.json (headline numbers), pulse.md (the same numbers as plain text for people and AI agents) and
// pulse.svg (a card of them) from site/data.json, using the same calculation as the dashboard (site/stats.js).
// The card shows the last 30 days unless --window says otherwise.
// Usage: node tools/pulse.js [data.json] [output dir] [--window all|last_7_days|last_30_days]
const fs = require("fs");
const path = require("path");
const DevStats = require("../site/stats.js");

const esc = s => String(s).replace(/[&<>"]/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));

const KIND_TEXT = { commit: "a direct commit", pr: "a PR", issue: "an issue", pr_comment: "a PR comment", issue_comment: "an issue comment" };
const listOr = a => a.length < 2 ? a.join("") : `${a.slice(0, -1).join(", ")} or ${a[a.length - 1]}`;

function pulse(d) {
  const { first, windows } = DevStats.days(d), rows = d.activity.rows, merged = d.activity.merged || [], out = { schema_version: d.schema_version || null, counted: DevStats.countedKinds(d), exclude_self_comments: d.exclude_self_comments !== false, generated: d.generated, as_of: d.activity.as_of || null, since: first, repos: d.repos.map(r => r.name), windows: {} };
  for (const [name, win] of Object.entries(windows)) {
    const R = DevStats.compute(d, rows, win, null, merged), prev = DevStats.previous(win);
    const N = DevStats.newcomers(d, win, null);  // people whose first contribution falls in the window; `previous` is the count for the window before it (null when there is none)
    out.windows[name] = { ...win, ...DevStats.kpis(d, R, null), new_contributors: { total: N.count, nvidia: N.nv, external: N.ext, unaffiliated: N.una, previous: N.previous }, top_external_companies: DevStats.topCompanies(R, 5), previous: null };
    const RP = DevStats.responsiveness(d, win, null);  // null when the data has no PR times
    if (RP && RP.window) { const E = RP.window.ext, V = RP.window.nv; out.windows[name].pr_handling = { external: { opened: E.opened, median_first_reply_minutes: E.medianReply, no_response: E.closedNoReply + E.openNoReply }, nvidia: { opened: V.opened, median_first_reply_minutes: V.medianReply } }; }
    if (name !== "all" && prev.from >= first) out.windows[name].previous = { ...prev, ...DevStats.kpis(d, DevStats.compute(d, rows, prev, null, merged), null) };  // only if it has a full period of data
  }
  return out;
}

const REPO_URL = "https://github.com/dsx-ai-factory/dsx-os-devstats";
const W = 680, PAD = 24, BAR = W - 2 * PAD, MUTED = "#656d76";
const COLOR = { nv: "#76b900", ext: "#2563eb", una: "#d97706", commits: "#475569", prs: "#7c3aed", issues: "#0d9488", pr_comments: "#0ea5e9", issue_comments: "#e11d48" };
const UP = "#1a7f37", DOWN = "#cf222e";
const n0 = v => v.toLocaleString("en-US");
const dur = m => m == null ? "–" : m < 60 ? `${Math.round(m)} min` : m < 2880 ? `${+(m / 60).toFixed(1)} h` : `${+(m / 1440).toFixed(1)} days`;  // the same wording as the page's dur() in site/index.html
const pacific = iso => new Date(iso).toLocaleString("en-US", { timeZone: "America/Los_Angeles", month: "short", day: "numeric", year: "numeric", hour: "2-digit", minute: "2-digit", timeZoneName: "short" }).replace(/\s+/g, " ");  // times are Pacific, like the page's top bar; newer ICU puts a no-break space before AM/PM, so plain spaces keep the card the same on every Node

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

// A headline number with its label, a stacked bar and a legend. `parts` are [label, value, colour]; `legend2` is an
// optional second legend line. Without parts only the number, label and `note` are drawn.
function row(y, big, label, parts, total, note = "", delta = "", legend2 = "") {
  const live = parts.filter(([, v]) => v > 0);
  let x = PAD, bar = "";
  for (const [l, v, c] of live) { const w = BAR * v / total; bar += `<rect x="${x.toFixed(1)}" y="${y + 10}" width="${w.toFixed(1)}" height="14" fill="${c}"><title>${esc(l)}: ${n0(v)}</title></rect>`; x += w; }
  const legend = parts.map(([l, v, c], i) => `<tspan${i ? ' dx="16"' : ""} fill="${c}">■</tspan> ${esc(l)} ${n0(v)} (${esc(DevStats.pctLabel(v, total))})`).join("");
  return `<text x="${PAD}" y="${y}"><tspan font-size="26" font-weight="700" fill="#1f2328">${esc(big)}</tspan><tspan dx="8" font-size="15" fill="#1f2328">${esc(label)}</tspan>${!parts.length && note ? `<tspan dx="10" font-size="11.5" fill="${MUTED}">${esc(note)}</tspan>` : ""}</text>
${parts.length ? `<clipPath id="c${y}"><rect x="${PAD}" y="${y + 10}" width="${BAR}" height="14" rx="3"/></clipPath><g clip-path="url(#c${y})">${bar}</g>
<text x="${PAD}" y="${y + 42}" font-size="11.5" fill="${MUTED}">${note ? esc(note) + " " : ""}${legend}</text>` : ""}${legend2 ? `
<text x="${PAD}" y="${y + 58}" font-size="11.5" fill="${MUTED}">${legend2}</text>` : ""}${delta ? `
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

// "NVIDIA 52% · External 33% · Unaffiliated 15%" as coloured text, for a split from stats.js.
const whoLegend = (prefix, g) => `${esc(prefix)} ` + [["NVIDIA", g.nvidia_label, COLOR.nv], ["External", g.external_label, COLOR.ext], ["Unaffiliated", g.unaffiliated_label, COLOR.una]]
  .map(([l, v, c], i) => `<tspan${i ? ' dx="12"' : ""} fill="${c}">■</tspan> ${l} ${esc(v)}`).join("");
const whoParts = g => [["NVIDIA", g.nvidia, COLOR.nv], ["External", g.external, COLOR.ext], ["Unaffiliated", g.unaffiliated, COLOR.una]];

// Bus factor and elephant factor on one line: how few people account for half of all contributions, and how few companies for half of
// what identified companies contributed (unaffiliated people are not a company, so they are left out of the elephant factor).
const health = (y, k) => `<text x="${PAD}" y="${y}" font-size="15" fill="#1f2328">Health<tspan dx="8" font-size="11.5" fill="${MUTED}">bus factor ${k.bus_factor} (people) · elephant factor ${k.elephant_factor} (companies, not counting unaffiliated people)</tspan></text>`;

const Y0 = 122;  // top of the repositories row, below the title and the one-line summary

function card(p, window = "last_30_days") {
  const k = p.windows[window], t = k.types, prev = k.previous, days = span(k.from, k.to), top = k.top_external_companies, lines = repoLines(p.repos);
  const names = lines.map((l, i) => `<text x="${PAD}" y="${Y0 + 20 + i * 16}" font-size="12" fill="${MUTED}">${esc(l)}</text>`).join("");
  let y = Y0 + 20 + lines.length * 16 + 32;
  const out = [], put = (svg, advance) => { out.push(svg); y += advance; };
  const tr = (cur, before) => prev ? trend(cur, before, days) : "";
  put(row(y, n0(k.contributions.total), "contributions", [["Direct commits", t.commits, COLOR.commits], ["PRs", t.prs, COLOR.prs], ["Issues", t.issues, COLOR.issues], ["PR comments", t.pr_comments, COLOR.pr_comments], ["Issue comments", t.issue_comments, COLOR.issue_comments]], k.contributions.total, "", tr(k.contributions.total, prev?.contributions.total), whoLegend("By who:", k.contributions)), 100);
  put(row(y, n0(k.merged_prs.total), "merged PRs", whoParts(k.merged_prs), k.merged_prs.total, "", tr(k.merged_prs.total, prev?.merged_prs.total)), 84);
  const ph = k.pr_handling;  // not there when the data has no PR times
  if (ph) put(row(y, dur(ph.external.median_first_reply_minutes), "typical first reply, External PRs", [], 0, `NVIDIA ${dur(ph.nvidia.median_first_reply_minutes)} · ${ph.external.opened ? DevStats.pctLabel(ph.external.no_response, ph.external.opened) : "–"} of External PRs had no response`), 44);
  put(row(y, n0(k.contributors.total), "contributors", whoParts(k.contributors), k.contributors.total, "", prev ? trend(k.contributors.total, prev.contributors.total, days) + `<tspan fill="${MUTED}"> · external </tspan>` + arrow(k.contributors.external_pct - prev.contributors.external_pct, `${Math.abs(k.contributors.external_pct - prev.contributors.external_pct)} pts`) : ""), 84);
  const nc = k.new_contributors;
  put(nc.total ? row(y, n0(nc.total), "new contributors", whoParts(nc), nc.total, "", nc.previous == null ? "" : trend(nc.total, nc.previous, days)) : row(y, "0", "new contributors", [], 0, "first contribution in this period", nc.previous == null ? "" : trend(0, nc.previous, days)), nc.total ? 84 : 44);
  put(row(y, n0(k.external_companies), "external companies", [], 0, "unaffiliated people not included", tr(k.external_companies, prev?.external_companies)), 44);
  put(health(y, k), 30);
  if (top.length) put(topCompanies(y, top), 14 + top.length * 22 + 26);
  const height = y + 14;
  return `<svg xmlns="http://www.w3.org/2000/svg" width="${W}" height="${height}" viewBox="0 0 ${W} ${height}" font-family="-apple-system,Segoe UI,Helvetica,Arial,sans-serif">
<title>DSX OS DevStats</title><rect x=".5" y=".5" width="${W - 1}" height="${height - 1}" rx="8" fill="#fff" stroke="#d0d7de"/><rect x="1" y="1" width="${W - 2}" height="6" rx="3" fill="${COLOR.nv}"/>
<text x="${PAD}" y="40" font-size="18" font-weight="700" fill="#1f2328">DSX OS DevStats</text>
<text x="${PAD}" y="58" font-size="12" fill="${MUTED}">${esc(WINDOW_NAMES[window])}: ${esc(k.from)} to ${esc(k.to)} (${days} days) · refreshed ${esc(pacific(p.generated))}</text>
<text x="${PAD}" y="${Y0}"><tspan font-size="26" font-weight="700" fill="#1f2328">${n0(k.repositories)}</tspan><tspan dx="8" font-size="15" fill="#1f2328">repositories</tspan></text>
<text x="${PAD}" y="84" font-size="14" font-weight="600" fill="#1f2328">${n0(k.repositories)} repos · ${n0(k.contributions.total)} contributions · ${n0(k.merged_prs.total)} merged PRs · ${n0(k.contributors.total)} contributors</text>
${names}
${out.join("\n")}
<a href="${REPO_URL}"><text x="${PAD}" y="${height - 14}" font-size="11" fill="${MUTED}">Generated by DSX OS DevStats · ${REPO_URL.replace("https://", "")}</text></a>
</svg>
`;
}

// The same numbers as pulse.json, as plain Markdown with the definitions an agent needs to read them correctly.
const who = g => `NVIDIA ${n0(g.nvidia)} (${g.nvidia_label}), External ${n0(g.external)} (${g.external_label}), Unaffiliated ${n0(g.unaffiliated)} (${g.unaffiliated_label})`;
const vs = (cur, prev) => prev == null ? "" : prev === 0 ? (cur ? "; the previous period had none" : "") : `; ${cur >= prev ? "up" : "down"} ${Math.abs(Math.round(100 * (cur - prev) / prev))}% from ${n0(prev)} in the previous period`;

function digest(p) {
  const lines = [
    "# DSX OS DevStats: summary", "",
    `Refreshed ${pacific(p.generated)}. Data since ${p.since}. ${p.repos.length} repositories (listed at the end).`, "",
    "These are the same numbers the dashboard shows, computed by the same code. `pulse.json` has them as JSON, `data.json` has the full data, and `llms.txt` lists every file.", ""];
  const glance = p.windows.last_30_days;   // the question asked most, and the one a tool that cuts a long page would otherwise lose
  if (glance) {
    const change = vs(glance.merged_prs.total, glance.previous?.merged_prs.total).replace(/^; /, "");
    lines.push(`**Last 30 days at a glance:** ${n0(glance.merged_prs.total)} PRs merged${change ? ` (${change})` : ""}, ${n0(glance.contributions.total)} contributions, ${n0(glance.contributors.total)} contributors (${n0(glance.new_contributors.total)} new).`, "");
  }
  for (const name of ["last_30_days", "last_7_days", "all"].filter(n => p.windows[n])) {   // most asked first
    const k = p.windows[name], prev = k.previous, t = k.types, nc = k.new_contributors, ph = k.pr_handling;
    lines.push(`## ${WINDOW_NAMES[name]} (${k.from} to ${k.to})`, "",
      `- Contributions: ${n0(k.contributions.total)}${vs(k.contributions.total, prev?.contributions.total)}. By who: ${who(k.contributions)}.`,
      `- By type: ${n0(t.commits)} direct commits, ${n0(t.prs)} PRs, ${n0(t.issues)} issues, ${n0(t.pr_comments)} PR comments, ${n0(t.issue_comments)} issue comments.`,
      `- Merged PRs: ${n0(k.merged_prs.total)}${vs(k.merged_prs.total, prev?.merged_prs.total)}. By who: ${who(k.merged_prs)}.`,
      `- Contributors: ${n0(k.contributors.total)}${vs(k.contributors.total, prev?.contributors.total)}. By who: ${who(k.contributors)}.`,
      `- New contributors: ${n0(nc.total)}${vs(nc.total, nc.previous)}. By who: NVIDIA ${n0(nc.nvidia)}, External ${n0(nc.external)}, Unaffiliated ${n0(nc.unaffiliated)}.`,
      `- External companies: ${n0(k.external_companies)}${vs(k.external_companies, prev?.external_companies)}. Unaffiliated people are not counted as a company.`,
      `- Bus factor ${k.bus_factor} (people who account for half of all contributions). Elephant factor ${k.elephant_factor} (companies who account for half of what identified companies contributed).`);
    if (ph) lines.push(`- PR handling: External PRs opened ${n0(ph.external.opened)}, typical (median) first reply ${dur(ph.external.median_first_reply_minutes)}, ${n0(ph.external.no_response)} with no response. NVIDIA PRs opened ${n0(ph.nvidia.opened)}, typical (median) first reply ${dur(ph.nvidia.median_first_reply_minutes)}.`);
    if (k.top_external_companies.length) lines.push(`- Top external companies by contributions: ${k.top_external_companies.map(c => `${c.company} ${n0(c.contributions)} (${c.contributors} ${c.contributors === 1 ? "person" : "people"})`).join("; ")}.`);
    lines.push(`- Contributor tiers: ${k.tiers.map(x => `${x.name} (${x.max == null ? x.min + "+" : x.min === x.max ? x.min : x.min + "-" + x.max} contributions) ${n0(x.total)} people`).join("; ")}.`, "");
  }
  lines.push("## Definitions", "",
    "- **NVIDIA, External, Unaffiliated:** NVIDIA is a person whose company resolves to NVIDIA (including Run:ai). External is a person with another company. Unaffiliated is a person with no public evidence of a company. The rules are in https://github.com/dsx-ai-factory/dsx-os-devstats/blob/main/docs/affiliation.md.",
    `- **Contribution:** ${(p.counted || DevStats.countedKinds({})).length ? listOr((p.counted || DevStats.countedKinds({})).map(k => KIND_TEXT[k] || k)) : "no kind of activity is counted in this configuration, so the contribution counts above are zero"}. Bots${p.exclude_self_comments === false ? "" : " and a person's comments on their own PRs and issues"} are not counted.`,
    "- **Previous period:** the period of equal length just before the window. Not shown when the data does not cover it.",
    "- **Typical first reply:** the median time from a PR being opened to its first reply.", "",
    "## Repositories", "", p.repos.join(", "), "");
  return lines.join("\n");
}

if (require.main === module) {
  const args = process.argv.slice(2), i = args.indexOf("--window"), window = i < 0 ? "last_30_days" : args.splice(i, 2)[1];
  if (!WINDOW_NAMES[window]) { console.error(`error: --window must be one of ${Object.keys(WINDOW_NAMES).join(", ")}`); process.exit(2); }
  const [input = "site/data.json", dir = "site"] = args;
  const p = pulse(JSON.parse(fs.readFileSync(input, "utf8")));
  fs.writeFileSync(path.join(dir, "pulse.json"), JSON.stringify(p, null, 1) + "\n");
  fs.writeFileSync(path.join(dir, "pulse.md"), digest(p));
  fs.writeFileSync(path.join(dir, "pulse.svg"), card(p, window));
  const k = p.windows[window];
  console.log(`pulse (${WINDOW_NAMES[window].toLowerCase()}): ${k.merged_prs.total} merged PRs (${k.merged_prs.external_pct}% external), ${k.contributors.total} contributors, ${k.external_companies} external companies -> ${dir}/pulse.json, pulse.md, pulse.svg`);
}
module.exports = { pulse, card, digest, repoLines };
