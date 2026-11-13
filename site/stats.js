// The calculations behind the dashboard's numbers, shared by index.html and tools/pulse.js so they cannot disagree.
// Input is the parsed site/data.json. Works in the browser (global DevStats) and in Node (require).
const DevStats = (() => {
  const UNKNOWN = "Unaffiliated / Unknown";
  const FIELDS = ["commits", "prs", "issues", "pr_comments", "issue_comments"];
  const addDays = (day, n) => { const t = new Date(day + "T00:00:00Z"); t.setUTCDate(t.getUTCDate() + n); return t.toISOString().slice(0, 10); };

  // Everything for one window. `rows` are the daily activity rows (or the recent-event rows), `win` is {from, to},
  // `repoName` limits the numbers to one repo (the repositories list always covers every repo).
  const compute = (d, rows, win, repoName) => {
    const A = d.activity, counted = new Set(d.counted || []), isCounted = A.kinds.map(k => counted.has(k));
    const internal = new Set(d.companies.filter(c => c.internal).map(c => c.company));
    const per = new Map(), repoSets = A.repos.map(() => new Set()), monthly = {}, sel = repoName ? d.repos.findIndex(r => r.name === repoName) : -1;
    for (const [pi, ri, day, ...n] of rows) {
      if (day < win.from || day > win.to) continue;
      repoSets[ri].add(pi);                  // the repositories table always lists every repo
      if (sel >= 0 && ri !== sel) continue;  // everything else follows the selected repo
      let p = per.get(pi); if (!p) per.set(pi, p = { n: [0, 0, 0, 0, 0], repos: new Set(), last: "", rc: new Map() });
      n.forEach((v, i) => p.n[i] += v); p.repos.add(ri);
      // weight for "top repo": counted contributions first, other activity breaks ties
      p.rc.set(ri, (p.rc.get(ri) || 0) + n.reduce((a, v, i) => a + (isCounted[i] ? 1000 * v : v), 0));
      if (day > p.last) p.last = day;
      const contrib = n.reduce((a, v, i) => a + (isCounted[i] ? v : 0), 0), co = d.contributors[pi].company, mo = day.slice(0, 7);
      ((monthly[co] ??= {})[mo] ??= 0); monthly[co][mo] += contrib;
    }
    const people = [...per].map(([pi, p]) => {
      const base = d.contributors[pi], o = { ...base, idx: pi, nrepos: p.repos.size, last: p.last, toprepo: d.repos[[...p.rc].sort((a, b) => b[1] - a[1])[0][0]].name };
      FIELDS.forEach((f, i) => o[f] = p.n[i]); o.contributions = p.n.reduce((a, v, i) => a + (isCounted[i] ? v : 0), 0); return o;
    });
    const companies = {};
    for (const p of people) {
      const c = companies[p.company] ??= { company: p.company, internal: internal.has(p.company), people: 0, contributions: 0, commits: 0, prs: 0, issues: 0, pr_comments: 0, issue_comments: 0 };
      c.people++; c.contributions += p.contributions; FIELDS.forEach(f => c[f] += p[f]);
    }
    const repos = d.repos.map((r, i) => {
      const who = [...repoSets[i]].map(pi => d.contributors[pi]), out = who.filter(c => !internal.has(c.company));
      return { ...r, contributors: who.length, nvidia: who.length - out.length, other_company: out.filter(c => c.company !== UNKNOWN).length, no_company: out.filter(c => c.company === UNKNOWN).length, external_companies: new Set(out.filter(c => c.company !== UNKNOWN).map(c => c.company)).size };
    });
    return { people, companies: Object.values(companies), repos, monthly };
  };

  // The headline numbers for a result of compute(). Percentages are whole numbers.
  const kpis = (d, R, repoName) => {
    const internal = new Set(d.companies.filter(c => c.internal).map(c => c.company));
    const ppl = R.people, kind = c => c.company === UNKNOWN ? "una" : internal.has(c.company) ? "nv" : "ext";
    const nv = ppl.filter(c => kind(c) === "nv").length, named = ppl.filter(c => kind(c) === "ext").length, una = ppl.filter(c => kind(c) === "una").length;
    const pct = n => ppl.length ? Math.round(100 * n / ppl.length) : 0;
    const counted = new Set(d.counted || []), typeSum = (kind, f) => counted.has(kind) ? ppl.reduce((a, p) => a + p[f], 0) : 0;
    return {
      repositories: repoName ? 1 : d.repos.length,
      contributions: ppl.reduce((a, p) => a + p.contributions, 0),
      types: { prs: typeSum("pr", "prs"), issues: typeSum("issue", "issues"), pr_comments: typeSum("pr_comment", "pr_comments"), issue_comments: typeSum("issue_comment", "issue_comments") },
      contributors: ppl.length, nvidia: nv,
      external_contributors: named + una, with_company: named, no_company: una,
      external_companies: R.companies.filter(c => !c.internal && c.company !== UNKNOWN).length,
      affiliated_pct: pct(ppl.length - una), unaffiliated_pct: pct(una), external_share_pct: pct(named + una),
    };
  };

  // First and last day of the data, and the standard windows ending on the last day.
  const days = d => {
    const first = (d.window && d.window.since) || (d.activity.rows[0] ? d.activity.rows[0][2] : d.generated.slice(0, 10)), last = d.generated.slice(0, 10);
    return { first, last, windows: { all: { from: first, to: last }, last_7_days: { from: addDays(last, -6), to: last }, last_30_days: { from: addDays(last, -29), to: last } } };
  };

  // The window of the same length that ends the day before `win` starts.
  const previous = win => {
    const n = Math.round((new Date(win.to + "T00:00:00Z") - new Date(win.from + "T00:00:00Z")) / 864e5) + 1;
    return { from: addDays(win.from, -n), to: addDays(win.from, -1) };
  };

  // The `n` external companies (not NVIDIA, not "unaffiliated") with the most contributions in a result of compute().
  const topCompanies = (R, n) => R.companies.filter(c => !c.internal && c.company !== UNKNOWN)
    .sort((a, b) => b.contributions - a.contributions).slice(0, n).map(c => ({ company: c.company, contributors: c.people, contributions: c.contributions }));

  return { UNKNOWN, FIELDS, addDays, compute, kpis, days, previous, topCompanies };
})();
if (typeof module !== "undefined") module.exports = DevStats;
