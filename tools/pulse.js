#!/usr/bin/env node
// Writes pulse.json (headline numbers) and pulse.svg (a card of them) from site/data.json, using the same
// calculation as the dashboard (site/stats.js). Usage: node tools/pulse.js [data.json] [output dir]
const fs = require("fs");
const path = require("path");
const DevStats = require("../site/stats.js");

const esc = s => String(s).replace(/[&<>"]/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));

function pulse(d) {
  const { first, windows } = DevStats.days(d), rows = d.activity.rows, out = { generated: d.generated, as_of: d.activity.as_of || null, since: first, windows: {} };
  let all;
  for (const [name, win] of Object.entries(windows)) {
    const R = DevStats.compute(d, rows, win, null);
    out.windows[name] = { ...win, ...DevStats.kpis(d, R, null) };
    if (name === "all") all = R;
  }
  out.top_external_companies = all.companies.filter(c => !c.internal && c.company !== DevStats.UNKNOWN)
    .sort((a, b) => b.contributions - a.contributions).slice(0, 5).map(c => ({ company: c.company, contributors: c.people, contributions: c.contributions }));
  return out;
}

function card(p) {
  const k = p.windows.all;
  const tiles = [
    [k.repositories, "repositories", ""], [k.contributions.toLocaleString("en-US"), "contributions", ""], [k.contributors, "contributors", `${k.nvidia} NVIDIA`],
    [k.external_contributors, "external contributors", `${k.with_company} with a company`], [k.external_companies, "external companies", `${k.affiliated_pct}% affiliated`],
    [`${k.external_share_pct}%`, "external share", "of all contributors"],
  ];
  const cell = ([v, l, sub], i) => {
    const x = 24 + (i % 3) * 200, y = 96 + Math.floor(i / 3) * 78;
    return `<text x="${x}" y="${y}" font-size="30" font-weight="700" fill="#1f2328">${esc(v)}</text><text x="${x}" y="${y + 20}" font-size="13" fill="#1f2328">${esc(l)}</text>` +
      (sub ? `<text x="${x}" y="${y + 36}" font-size="11" fill="#656d76">${esc(sub)}</text>` : "");
  };
  return `<svg xmlns="http://www.w3.org/2000/svg" width="624" height="270" viewBox="0 0 624 270" font-family="-apple-system,Segoe UI,Helvetica,Arial,sans-serif">
<title>DSX OS DevStats</title><rect x=".5" y=".5" width="623" height="269" rx="8" fill="#fff" stroke="#d0d7de"/><rect x="1" y="1" width="622" height="6" rx="3" fill="#76b900"/>
<text x="24" y="40" font-size="18" font-weight="700" fill="#1f2328">DSX OS DevStats</text>
<text x="24" y="58" font-size="12" fill="#656d76">Contributions since ${esc(p.since)}, refreshed ${esc(p.generated.slice(0, 10))}</text>
${tiles.map(cell).join("\n")}
</svg>
`;
}

if (require.main === module) {
  const [input = "site/data.json", dir = "site"] = process.argv.slice(2);
  const p = pulse(JSON.parse(fs.readFileSync(input, "utf8")));
  fs.writeFileSync(path.join(dir, "pulse.json"), JSON.stringify(p, null, 1) + "\n");
  fs.writeFileSync(path.join(dir, "pulse.svg"), card(p));
  const k = p.windows.all;
  console.log(`pulse: ${k.contributors} contributors (${k.external_contributors} external), ${k.external_companies} external companies -> ${dir}/pulse.json, pulse.svg`);
}
module.exports = { pulse, card };
