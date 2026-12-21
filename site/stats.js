// SPDX-FileCopyrightText: Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
// SPDX-License-Identifier: Apache-2.0
// The calculations behind the dashboard's numbers, shared by index.html and tools/pulse.js so they cannot disagree.
// Input is the parsed site/data.json. Works in the browser (global DevStats) and in Node (require).
const DevStats = (() => {
  // The kinds of activity that count as a contribution. Data without `counted` (written before it existed) counts all five, for the page and for pulse.json alike.
  const countedKinds = d => d.counted || ["commit", "pr", "issue", "pr_comment", "issue_comment"];
  const UNKNOWN = "Unaffiliated / Unknown";
  const FIELDS = ["commits", "prs", "issues", "pr_comments", "issue_comments"];
  const addDays = (day, n) => { const t = new Date(day + "T00:00:00Z"); t.setUTCDate(t.getUTCDate() + n); return t.toISOString().slice(0, 10); };

  // "nv" (NVIDIA and other internal), "ext" (a company identified) or "una" (no company identified) for a company name.
  const kindFn = d => { const internal = new Set(d.companies.filter(c => c.internal).map(c => c.company)); return company => company === UNKNOWN ? "una" : internal.has(company) ? "nv" : "ext"; };

  // The smallest set of items (people or companies, as {value, ...}) whose contributions add up to at least half of the total,
  // largest first: the bus factor for people and the elephant factor for companies. Each item in `top` gets its `pct` of the total;
  // `pct` is the set's combined share. Empty (count 0) when there are no contributions.
  const leaders = items => {
    const v = items.filter(x => x.value > 0).sort((a, b) => b.value - a.value), total = v.reduce((a, x) => a + x.value, 0);
    let sum = 0, n = 0;
    while (n < v.length && sum * 2 < total) sum += v[n++].value;
    return { count: n, pct: total ? Math.round(100 * sum / total) : 0, total, top: v.slice(0, n).map(x => ({ ...x, pct: Math.round(100 * x.value / total) })) };
  };
  const factor = values => leaders([...values].map(value => ({ value }))).count;

  // Everything for one window. `rows` are the daily activity rows (or the recent-event rows), `win` is {from, to},
  // `repoName` limits the numbers to one repo, to a group of repos when it is "group:<name>", or to any list of repo names when it is an array
  // (the repositories list always covers every repo).
  const GROUP = "group:";
  // The repos a scope picks, as a test on the repo index; null for everything. Names that are not repos are dropped, and a scope that matches nothing is ignored.
  const repoMatch = (d, scope) => {
    if (!scope) return null;
    const names = Array.isArray(scope) ? scope : typeof scope === "string" && scope.startsWith(GROUP) ? ((d.groups || []).find(x => x.name === scope.slice(GROUP.length)) || { repos: [] }).repos : [scope];
    const set = new Set(names.map(n => d.repos.findIndex(r => r.name === n)).filter(i => i >= 0));
    return set.size ? ri => set.has(ri) : null;
  };
  const repoCount = (d, scope) => { const m = repoMatch(d, scope); return m ? d.repos.filter((r, i) => m(i)).length : d.repos.length; };
  // `merged` are the merged-PR entries, [contributor, repo, day, count] or, for a window of hours, [contributor, repo, timestamp].
  const compute = (d, rows, win, repoName, merged = []) => {
    const A = d.activity, counted = new Set(countedKinds(d)), isCounted = A.kinds.map(k => counted.has(k));
    const internal = new Set(d.companies.filter(c => c.internal).map(c => c.company));
    const coRepos = {}, per = new Map(), repoSets = A.repos.map(() => new Set()), monthly = {}, match = repoMatch(d, repoName);
    const repoPeople = A.repos.map(() => new Map()), repoCos = A.repos.map(() => new Map());  // contributions per person and per company in each repo, for the factors
    for (const [pi, ri, day, ...n] of rows) {
      if (day < win.from || day > win.to) continue;
      repoSets[ri].add(pi);                  // the repositories table always lists every repo
      const contrib = n.reduce((a, v, i) => a + (isCounted[i] ? v : 0), 0), co = d.contributors[pi].company;
      repoPeople[ri].set(pi, (repoPeople[ri].get(pi) || 0) + contrib); repoCos[ri].set(co, (repoCos[ri].get(co) || 0) + contrib);
      if (match && !match(ri)) continue;  // everything else follows the selected repo or group
      let p = per.get(pi); if (!p) per.set(pi, p = { n: [0, 0, 0, 0, 0], repos: new Set(), last: "", rc: new Map(), byRepo: new Map() });
      n.forEach((v, i) => p.n[i] += v); p.repos.add(ri);
      // weight for "top repo": counted contributions first, other activity breaks ties
      p.rc.set(ri, (p.rc.get(ri) || 0) + n.reduce((a, v, i) => a + (isCounted[i] ? 1000 * v : v), 0));
      if (day > p.last) p.last = day;
      p.byRepo.set(ri, (p.byRepo.get(ri) || 0) + contrib);  // counted contributions in each repo, for the repos list
      const mo = day.slice(0, 7);
      ((monthly[co] ??= {})[mo] ??= 0); monthly[co][mo] += contrib;
      const cr = (coRepos[co] ??= new Map()).get(ri) || { contributions: 0, people: new Set() };  // what each company does in each repo
      cr.contributions += contrib; cr.people.add(pi); coRepos[co].set(ri, cr);
    }
    const people = [...per].map(([pi, p]) => {
      const base = d.contributors[pi], o = { ...base, idx: pi, nrepos: p.repos.size, last: p.last, toprepo: d.repos[[...p.rc].sort((a, b) => b[1] - a[1])[0][0]].name };
      o.repos = [...p.byRepo].map(([ri, v]) => ({ name: d.repos[ri].name, contributions: v })).sort((a, b) => b.contributions - a.contributions);
      FIELDS.forEach((f, i) => o[f] = p.n[i]); o.contributions = p.n.reduce((a, v, i) => a + (isCounted[i] ? v : 0), 0); return o;
    });
    const companies = {};
    for (const p of people) {
      const c = companies[p.company] ??= { company: p.company, internal: internal.has(p.company), people: 0, contributions: 0, commits: 0, prs: 0, issues: 0, pr_comments: 0, issue_comments: 0 };
      c.people++; c.contributions += p.contributions; FIELDS.forEach(f => c[f] += p[f]);
    }
    for (const c of Object.values(companies)) c.repos = [...(coRepos[c.company] || [])].map(([ri, v]) => ({ name: d.repos[ri].name, contributions: v.contributions, people: v.people.size })).sort((a, b) => b.contributions - a.contributions);
    // contributors, factors and company counts for one repo or for a group of repos (people and companies counted once across the group)
    const rollup = idx => {
      const set = new Set(), byPerson = new Map(), byCo = new Map();
      for (const i of idx) {
        repoSets[i].forEach(pi => set.add(pi));
        for (const [pi, v] of repoPeople[i]) byPerson.set(pi, (byPerson.get(pi) || 0) + v);
        for (const [c, v] of repoCos[i]) byCo.set(c, (byCo.get(c) || 0) + v);
      }
      const who = [...set].map(pi => d.contributors[pi]), out = who.filter(c => !internal.has(c.company)), named = out.filter(c => c.company !== UNKNOWN);
      return { bus_factor: factor(byPerson.values()), elephant_factor: factor([...byCo].filter(([c]) => c !== UNKNOWN).map(([, v]) => v)), contributors: who.length, nvidia: who.length - out.length,
        other_company: named.length, no_company: out.length - named.length, external_companies: new Set(named.map(c => c.company)).size, contributions: [...byPerson.values()].reduce((a, v) => a + v, 0) };
    };
    const repos = d.repos.map((r, i) => ({ ...r, ...rollup([i]) }));
    const groups = (d.groups || []).map(g => ({ name: g.name, repos: g.repos.length, ...rollup(g.repos.map(n => d.repos.findIndex(r => r.name === n)).filter(i => i >= 0)) }));
    const kind = kindFn(d), mergedBy = { nv: 0, ext: 0, una: 0 };
    for (const [pi, ri, day, n = 1] of merged) {
      if (day < win.from || day > win.to || (match && !match(ri))) continue;
      mergedBy[kind(d.contributors[pi].company)] += n;
    }
    return { people, companies: Object.values(companies), repos, groups, countries: countryRows(d, people), monthly, merged: mergedBy };
  };

  // Contributors and contributions per country, for the people in the window and scope. Empty when the data has no countries at all
  // (older data); a person whose location names no country we know is "Unknown". Counts only: nobody's country is listed by name.
  const UNKNOWN_COUNTRY = "Unknown";
  const countryRows = (d, people) => {
    if (!d.contributors.some(c => "country" in c)) return [];
    const kind = kindFn(d), by = {};
    for (const p of people) {
      const name = p.country || UNKNOWN_COUNTRY, r = by[name] ??= { country: name, contributors: 0, nvidia: 0, other_company: 0, no_company: 0, contributions: 0 };
      r.contributors++; r.contributions += p.contributions;
      const k = kind(p.company); k === "nv" ? r.nvidia++ : k === "ext" ? r.other_company++ : r.no_company++;
    }
    return Object.values(by);
  };

  // "12%" for display. A count above zero never shows as "0%" ("<1%"), and one short of the total never as "100%" (">99%").
  const pctLabel = (n, total) => {
    const p = total ? Math.round(100 * n / total) : 0;
    return n > 0 && p === 0 ? "<1%" : n < total && p === 100 ? ">99%" : p + "%";
  };

  // A count split into NVIDIA, external (company identified) and unaffiliated, with whole-number percentages of the total.
  const split = g => {
    const total = g.nv + g.ext + g.una, pct = n => total ? Math.round(100 * n / total) : 0;
    return { total, nvidia: g.nv, external: g.ext, unaffiliated: g.una, nvidia_pct: pct(g.nv), external_pct: pct(g.ext), unaffiliated_pct: pct(g.una),
             nvidia_label: pctLabel(g.nv, total), external_label: pctLabel(g.ext, total), unaffiliated_label: pctLabel(g.una, total) };
  };

  // The headline numbers for a result of compute(): merged PRs, contributions and contributors each split three ways,
  // the external companies, and the contributors in each tier (by contributions in the window).
  const kpis = (d, R, repoName) => {
    const kind = kindFn(d), ppl = R.people, by = { contributions: { nv: 0, ext: 0, una: 0 }, contributors: { nv: 0, ext: 0, una: 0 } };
    for (const p of ppl) { const k = kind(p.company); by.contributions[k] += p.contributions; by.contributors[k]++; }
    // everyone is in exactly one tier: people with activity but no counted contribution (for example, commits are not counted by this configuration) get their own row
    const tiers = (d.tiers ? [{ name: "No counted contribution", min: 0, max: 0 }, ...d.tiers] : []).map(t => {
      const g = { nv: 0, ext: 0, una: 0 };
      for (const p of ppl) if (p.contributions >= t.min && (t.max == null || p.contributions <= t.max)) g[kind(p.company)]++;
      return { name: t.name, min: t.min, max: t.max, ...split(g) };
    }).filter(t => t.min > 0 || t.total > 0);  // the no-contribution row appears only when someone is in it
    const counted = new Set(countedKinds(d)), typeSum = (kind, f) => counted.has(kind) ? ppl.reduce((a, p) => a + p[f], 0) : 0;
    return {
      repositories: repoCount(d, repoName),
      types: { commits: typeSum("commit", "commits"), prs: typeSum("pr", "prs"), issues: typeSum("issue", "issues"), pr_comments: typeSum("pr_comment", "pr_comments"), issue_comments: typeSum("issue_comment", "issue_comments") },
      merged_prs: split(R.merged), contributions: split(by.contributions), contributors: split(by.contributors),
      external_companies: R.companies.filter(c => !c.internal && c.company !== UNKNOWN).length,
      bus_factor: factor(ppl.map(p => p.contributions)),
      elephant_factor: factor(R.companies.filter(c => c.company !== UNKNOWN).map(c => c.contributions)),  // companies only: NVIDIA counts, "unaffiliated" is not a company
      tiers,
    };
  };

  // The bus factor (people) and elephant factor (companies) with who they are, for a result of compute(). Companies only:
  // NVIDIA counts, "unaffiliated" is not one company, so the elephant factor's percentages are of what companies contributed.
  const health = R => ({
    bus: leaders(R.people.map(p => ({ name: p.name || p.login || "", login: p.login, company: p.company, repos: p.repos.map(r => r.name), value: p.contributions }))),
    elephant: leaders(R.companies.filter(c => c.company !== UNKNOWN).map(c => ({ name: c.company, repos: c.repos.map(r => r.name), value: c.contributions }))),
  });

  // How concentrated the contributions are, for a result of compute(). "contributions" mode: the fewest people whose contributions add up to
  // at least `pct`% of the total (50 gives the bus factor). "contributors" mode: the busiest `pct`% of the people who made a contribution.
  // Either way the set is split into NVIDIA / external / unaffiliated and its companies are named; people with no company are not one company.
  const concentration = (R, d, mode, pct) => {
    const kind = kindFn(d), people = R.people.filter(p => p.contributions > 0)
      .sort((a, b) => b.contributions - a.contributions || String(a.login || a.name).localeCompare(String(b.login || b.name)));
    const total = people.reduce((a, p) => a + p.contributions, 0), n = people.length;
    let count = 0, sum = 0;
    if (mode === "contributors") count = n ? Math.min(n, Math.max(1, Math.ceil(n * pct / 100))) : 0;
    else while (count < n && sum * 100 < total * pct) sum += people[count++].contributions;
    const top = people.slice(0, count), groups = { nv: 0, ext: 0, una: 0 }, byCompany = new Map();
    for (const p of top) {
      groups[kind(p.company)]++;
      if (p.company !== UNKNOWN) byCompany.set(p.company, (byCompany.get(p.company) || 0) + 1);
    }
    const companies = [...byCompany].map(([name, count]) => ({ name, count })).sort((a, b) => b.count - a.count || a.name.localeCompare(b.name));
    return { mode, pct, count, people: n, total, contributions: top.reduce((a, p) => a + p.contributions, 0), groups, companies };
  };

  // People with at least one counted contribution in each month of the window, for the "Active contributors" view.
  // `rows` are the daily rows for the window; first appearances are looked up in all the data, so a window that starts late does not
  // make everyone "new". For each month: the people split by NVIDIA / external / unaffiliated, how many are new (their first month with a
  // counted contribution in this data) and how many are returning, and how many of the previous month's people came back.
  // `groups` (a Set of "nv", "ext", "una") limits everything to those people, retention included.
  // The first month of the data has no history, so it is marked `baseline` and its people are not called new.
  const peopleByMonth = (d, rows, win, repoName, groups = null) => {
    const A = d.activity, counted = new Set(countedKinds(d)), isCounted = A.kinds.map(k => counted.has(k)), kind = kindFn(d);
    const match = repoMatch(d, repoName), hit = n => n.some((v, i) => isCounted[i] && v > 0);
    const skip = pi => groups && !groups.has(kind(d.contributors[pi].company));  // `groups` limits the view to some of "nv", "ext", "una"
    const first = new Map(), everyMonth = {};  // person -> first month in all the data; month -> people active in it in the selected repository
    let start = d.window && d.window.since ? d.window.since.slice(0, 7) : "";  // the first month of the data, whoever is shown: it has no history
    for (const [pi, ri, day, ...n] of A.rows) {
      const mo = day.slice(0, 7);
      if (!start || mo < start) start = mo;  // activity that is not counted still shows when the data starts
      if (!hit(n) || skip(pi)) continue;
      if (!first.has(pi) || mo < first.get(pi)) first.set(pi, mo);  // new means new to the data, whichever repository is selected
      if (!match || match(ri)) (everyMonth[mo] ??= new Set()).add(pi);
    }
    const inWin = {};
    for (const [pi, ri, day, ...n] of rows) {
      if (day < win.from || day > win.to || (match && !match(ri)) || !hit(n) || skip(pi)) continue;
      (inWin[day.slice(0, 7)] ??= new Set()).add(pi);
    }
    const shift = (m, by) => { const t = new Date(m + "-01T00:00:00Z"); t.setUTCMonth(t.getUTCMonth() + by); return t.toISOString().slice(0, 7); };
    const out = [];
    for (let month = win.from.slice(0, 7); month <= win.to.slice(0, 7); month = shift(month, 1)) {  // every month of the window, including months with nobody
      const who = [...(inWin[month] || [])], g = { nv: 0, ext: 0, una: 0 }, baseline = month === start, before = everyMonth[shift(month, -1)] || new Set(), now = everyMonth[month] || new Set();
      for (const pi of who) g[kind(d.contributors[pi].company)]++;
      const fresh = baseline ? 0 : who.filter(pi => first.get(pi) === month).length;
      // retention uses the whole of both months, not just the days inside the window, so a window that starts or ends mid-month does not distort it
      out.push({ month, start, total: who.length, ...g, fresh, returning: baseline ? 0 : who.length - fresh, baseline, previous_month: shift(month, -1), previous: before.size, retained: [...before].filter(pi => now.has(pi)).length });
    }
    return out;
  };

  // Retention for the latest complete month (one before the month of `generated`) of a result of peopleByMonth(): how many of the
  // previous month's people were active again. Null when there is no complete month or nobody was active the month before it.
  const latestRetention = (months, generated) => {
    const done = months.filter(m => m.month < generated.slice(0, 7)), last = done[done.length - 1];
    return last && last.previous ? { month: last.month, previous_month: last.previous_month, retained: last.retained, previous: last.previous, pct: Math.round(100 * last.retained / last.previous) } : null;
  };

  // First-time contributors: people whose first counted contribution in all the data falls inside the window. The month the data starts
  // has no history, so nobody is a newcomer in it (as in peopleByMonth). With a repository selected, only newcomers who contributed to it
  // in the window are listed, but "first" is still their first contribution anywhere. For a window of hours the days it touches are used.
  // Each entry: the person, their first day and repository, and their counted contributions in the window (and repository).
  const newcomerList = (d, win, repoName) => {
    const A = d.activity, counted = new Set(countedKinds(d)), isCounted = A.kinds.map(k => counted.has(k)), kind = kindFn(d);
    const match = repoMatch(d, repoName), from = win.from.slice(0, 10), to = win.to.slice(0, 10);
    let start = d.window && d.window.since ? d.window.since.slice(0, 7) : "";
    const first = new Map(), inWin = new Map();  // person -> [first day, repository index]; person -> counted contributions in the window
    for (const [pi, ri, day, ...n] of A.rows) {
      const mo = day.slice(0, 7);
      if (!start || mo < start) start = mo;
      const c = n.reduce((t, v, i) => t + (isCounted[i] ? v : 0), 0);
      if (!c) continue;
      const f = first.get(pi);
      if (!f || day < f[0] || (day === f[0] && ri < f[1])) first.set(pi, [day, ri]);
      if (day >= from && day <= to && (!match || match(ri))) inWin.set(pi, (inWin.get(pi) || 0) + c);
    }
    const list = [], by = { nv: 0, ext: 0, una: 0 };
    for (const [pi, [day, ri]] of first) {
      if (day < from || day > to || day.slice(0, 7) === start || !inWin.has(pi)) continue;
      const c = d.contributors[pi];
      by[kind(c.company)]++;
      list.push({ name: c.name || c.login || "", login: c.login, company: c.company, first: day, repo: d.repos[ri].name, contributions: inWin.get(pi) });
    }
    list.sort((a, b) => b.first.localeCompare(a.first) || b.contributions - a.contributions);
    return { count: list.length, ...by, list };
  };

  // The newcomers in the window, and the count for the window of the same length before it (null for a window of hours, or when that
  // window would start before the data). The earlier window is not followed back any further.
  const newcomers = (d, win, repoName) => {
    const prev = win.hours ? null : previous(win);
    return { ...newcomerList(d, win, repoName), previous: prev && prev.from >= days(d).first ? newcomerList(d, prev, repoName).count : null };
  };

  // Contributors with at least one counted contribution in a result of compute().
  const active = R => R.people.filter(p => p.contributions > 0).length;

  // Active contributors in the window and in the window of the same length before it (null when that would start before the data
  // or the window is a window of hours), with the change in percent.
  const momentum = (d, rows, win, repoName, merged, R) => {
    const now = active(R), prevWin = win.hours ? null : previous(win), first = days(d).first;
    if (!prevWin || prevWin.from < first) return { now, previous: null, change: null, days: null };
    const before = active(compute(d, rows, prevWin, repoName, merged));
    return { now, previous: before, change: before ? Math.round(100 * (now - before) / before) : null, days: Math.round((new Date(win.to + "T00:00:00Z") - new Date(win.from + "T00:00:00Z")) / 864e5) + 1 };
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

  // How quickly PRs are answered, from d.prs (see collector/aggregate.py pr_timeline). Two parts:
  //  - window: the PRs opened in the window (null when win is null, as for "the last 24 hours"), per kind of author (nv / ext / una / all):
  //    how many were opened, got a reply from someone other than the author, were merged, were closed without a merge, are still open, were closed with no reply, are still open with no reply (and the days the longest has waited), the median minutes to the first reply and to the merge,
  //  - open: the PRs still open when the data was fetched, by age band and kind of author, and the oldest open external ones.
  // Both follow the selected repository or group. `previous` is the window of the same length before, or null when the data does not reach back.
  const DAY = 1440, BANDS = [[0, 7, "Under 7 days"], [7, 30, "7 to 30 days"], [30, 90, "30 to 90 days"], [90, Infinity, "Over 90 days"]];
  // The value that `p` percent of the numbers do not exceed (nearest rank), for p = 90 the "slowest 1 in 10" starts there. Not shown for fewer than MIN_FOR_SLOW
  // numbers: with a handful of PRs the top tenth is one or two of them and moves with each.
  const MIN_FOR_SLOW = 20;
  const percentile = (a, p) => { if (!a.length) return null; const s = [...a].sort((x, y) => x - y); return s[Math.max(0, Math.ceil(p / 100 * s.length) - 1)]; };
  const slow = a => a.length >= MIN_FOR_SLOW ? percentile(a, 90) : null;
  // an age in days as shown in a table: one decimal, and "<0.1" for a PR opened moments ago, so it never reads "0" (a cell showing "0" means none)
  const ageLabel = days => days < 0.05 ? "<0.1" : String(+days.toFixed(1));
  const median = a => { if (!a.length) return null; const s = [...a].sort((x, y) => x - y), m = s.length >> 1; return s.length % 2 ? s[m] : (s[m - 1] + s[m]) / 2; };
  const responsiveness = (d, win, repoName) => {
    const P = d.prs;
    if (!P || !P.base || !P.rows.length) return null;
    const kind = kindFn(d), match = repoMatch(d, repoName), base = Date.parse(P.base), asOf = (Date.parse(d.activity.as_of) - base) / 6e4;
    const minute = (day, end) => (Date.parse(day + (end ? "T23:59:59Z" : "T00:00:00Z")) - base) / 6e4;
    const over = w => {
      const from = minute(w.from), to = minute(w.to, true), g = {};
      const acc = () => ({ opened: 0, replied: 0, merged: 0, closed: 0, stillOpen: 0, closedNoReply: 0, openNoReply: 0, oldestNoReply: 0, reply: [], merge: [] });
      const by = { nv: acc(), ext: acc(), una: acc(), all: acc() };
      for (const [pi, ri, t, status, merge, reply] of P.rows) {
        if (t < from || t > to || (match && !match(ri))) continue;
        for (const x of [by[kind(d.contributors[pi].company)], by.all]) {
          x.opened++;
          if (reply >= 0) { x.replied++; x.reply.push(reply); }
          if (status === 1) { x.merged++; x.merge.push(merge); }
          if (status === 2) x.closed++;                        // closed without a merge
          if (status === 0) x.stillOpen++;
          if (reply < 0 && status === 2) x.closedNoReply++;    // someone contributed and was closed on without a word
          if (reply < 0 && status === 0) { x.openNoReply++; x.oldestNoReply = Math.max(x.oldestNoReply, (asOf - t) / DAY); }  // still waiting for a first reply, and for how long the longest has
        }
      }
      for (const k of Object.keys(by)) { const x = by[k]; g[k] = { opened: x.opened, replied: x.replied, merged: x.merged, closed: x.closed, stillOpen: x.stillOpen, closedNoReply: x.closedNoReply, openNoReply: x.openNoReply, oldestNoReply: x.oldestNoReply, medianReply: median(x.reply), medianMerge: median(x.merge), slowReply: slow(x.reply), slowMerge: slow(x.merge) }; }
      return g;
    };
    const prev = win && previous(win), firstDay = ((d.window && d.window.since) || P.base).slice(0, 10);  // where collection starts: a quiet first weeks still count as covered
    const titles = new Map(P.open.map(([ri, n, title, url]) => [ri + ":" + n, { title, url }]));
    const bands = BANDS.map(([lo, hi, label]) => ({ label, nv: 0, ext: 0, una: 0, all: 0 })), oldest = [], ages = { nv: [], ext: [], una: [], all: [] };
    for (const [pi, ri, t, status, , reply, number] of P.rows) {
      if (status !== 0 || (match && !match(ri))) continue;
      const age = Math.max(0, (asOf - t) / DAY), c = d.contributors[pi], k = kind(c.company), b = bands[BANDS.findIndex(([lo, hi]) => age >= lo && age < hi)];  // a PR opened after the data was fetched (age below 0) counts as under 7 days
      b[k]++; b.all++; ages[k].push(age); ages.all.push(age);
      if (k === "ext") oldest.push({ repo: d.repos[ri].name, number, ...(titles.get(ri + ":" + number) || {}), author: c.name || c.login || "", login: c.login, company: c.company, days: age, replied: reply >= 0 });
    }
    oldest.sort((a, b) => b.days - a.days);
    // how long the open PRs have been open, in days: the middle one and the longest, per kind of author (the mean is left out: a few stuck PRs make it misleading)
    const age = Object.fromEntries(Object.entries(ages).map(([k, a]) => [k, { count: a.length, median: median(a), oldest: a.length ? a.reduce((m, x) => Math.max(m, x), 0) : null }]));
    return {
      window: win ? over(win) : null, previous: prev && prev.from >= firstDay ? over(prev) : null,
      open: { bands, total: bands.reduce((a, b) => a + b.all, 0), age, oldestExternal: oldest },
    };
  };

  // The PRs behind one cell of the response time tables, for a kind of author ("nv", "ext", "una" or "all") and `what`:
  //   "opened", "replied", "merged", "closed" (without a merge), "stillopen", "noresponse" (closed or still open, with no reply), "closednoreply", "opennoreply",
  //   "slowreply" and "slowmerge" (the slowest tenth, at or above the 90th percentile; none when there are fewer than MIN_FOR_SLOW to judge by),
  //   or "open0".."open3" (still open, by age band) and "openall" (every open PR, the longest-open first; the list behind the Oldest row); these ignore the window.
  //   Same selection as responsiveness(), so a count and its list agree.
  // Returns {total, rows}; a row has the repo, number, link, title (open PRs only), author, company, the day it was opened, status ("open", "merged", "closed"),
  // the minutes to the first reply and to the merge (-1 for none) and, for an open PR, the days it has been open. Sorted for reading: slowest first for the
  // slow lists, oldest first for open PRs, newest first for the rest.
  const prList = (d, win, repoName, kindSel, what) => {
    const P = d.prs;
    if (!P || !P.base || !P.rows.length) return { total: 0, rows: [] };
    const kind = kindFn(d), match = repoMatch(d, repoName), base = Date.parse(P.base), asOf = (Date.parse(d.activity.as_of) - base) / 6e4;
    const openAll = what === "openall", open = /^open\d$/.test(what) || openAll, band = open && !openAll ? +what.slice(4) : -1, titles = new Map(P.open.map(([ri, n, title, url]) => [ri + ":" + n, title]));
    const from = win && (Date.parse(win.from + "T00:00:00Z") - base) / 6e4, to = win && (Date.parse(win.to + "T23:59:59Z") - base) / 6e4;
    const out = [];
    for (const [pi, ri, t, status, merge, reply, number] of P.rows) {
      if (match && !match(ri)) continue;
      const c = d.contributors[pi];
      if (kindSel !== "all" && kind(c.company) !== kindSel) continue;
      const age = Math.max(0, (asOf - t) / DAY);
      if (open) { if (status !== 0 || (!openAll && BANDS.findIndex(([lo, hi]) => age >= lo && age < hi) !== band)) continue; }
      else if (!win || t < from || t > to) continue;
      if (what === "replied" && reply < 0) continue;
      if (what === "noresponse" && !(status !== 1 && reply < 0)) continue;
      if (what === "closednoreply" && !(status === 2 && reply < 0)) continue;
      if (what === "opennoreply" && !(status === 0 && reply < 0)) continue;
      if (what === "closed" && status !== 2) continue;
      if (what === "stillopen" && status !== 0) continue;
      if ((what === "merged" || what === "slowmerge") && status !== 1) continue;
      if (what === "slowreply" && reply < 0) continue;
      const repo = d.repos[ri];
      out.push({ repo: repo.name, number, url: repo.url ? `${repo.url}/pull/${number}` : "", title: titles.get(ri + ":" + number) || "", author: c.name || c.login || "", login: c.login, company: c.company,
        opened: new Date(base + t * 6e4).toISOString().slice(0, 10), t, status: status === 1 ? "merged" : status === 0 ? "open" : "closed", reply, merge, days: status === 0 ? age : null });
    }
    let rows = out;
    if (what === "slowreply" || what === "slowmerge") {
      const key = what === "slowreply" ? "reply" : "merge", cut = slow(out.map(r => r[key]));
      rows = cut == null ? [] : out.filter(r => r[key] >= cut).sort((a, b) => b[key] - a[key]);
    } else if (open || what === "opennoreply" || what === "noresponse") rows.sort((a, b) => a.t - b.t);
    else rows.sort((a, b) => b.t - a.t);
    return { total: rows.length, rows };
  };

  // The `n` external companies (not NVIDIA, not "unaffiliated") with the most contributions in a result of compute().
  const topCompanies = (R, n) => R.companies.filter(c => !c.internal && c.company !== UNKNOWN)
    .sort((a, b) => b.contributions - a.contributions).slice(0, n).map(c => ({ company: c.company, contributors: c.people, contributions: c.contributions }));

  // ---- the date window the page opens on and how it is kept in the URL
  // No query string means the last DEFAULT_DAYS days (or all the data when it is shorter). `?last=all` is the whole range, `?last=24h`
  // the last 24 hours, `?from=&to=` any dates. A start date can be any day in the past and is kept as typed; days before a repository's data
  // begins count as no activity.
  const DEFAULT_DAYS = 30;  // the same as the summary card (tools/pulse.js)
  const defaultWindow = (firstDay, lastDay) => { const from = addDays(lastDay, 1 - DEFAULT_DAYS); return { from: from < firstDay ? firstDay : from, to: lastDay }; };
  // The window a query string asks for; `get` reads one parameter (null when absent). `{ hours: true }` is the last 24 hours.
  const parseWindow = (get, firstDay, lastDay) => {
    const ok = v => /^\d{4}-\d{2}-\d{2}$/.test(v || ""), last = get("last"), from = get("from"), to = get("to");
    if (last === "24h") return { hours: true };
    if (last === "all") return { from: firstDay, to: lastDay };
    if (!ok(from) && !ok(to)) return defaultWindow(firstDay, lastDay);
    return { from: ok(from) ? from : firstDay, to: ok(to) ? to : lastDay };
  };
  // A requested date range, as asked: any start day is kept, only an end after lastDay is cut back to it. { error } when the start is
  // after the end, or after lastDay (the last refresh). Used for the picker and for dates read from the URL.
  const checkWindow = (from, to, lastDay) => {
    if (from > to) return { error: "Start date must be on or before the end date." };
    const end = to > lastDay ? lastDay : to;
    if (from > end) return { error: `The data ends on ${lastDay}, so the start date must be on or before it.` };  // a window wholly after the last refresh
    return { from, to: end };
  };
  // The query parameters that show a window again ({} for the default, which needs none).
  const windowParams = (w, firstDay, lastDay) => {
    if (w.hours) return { last: "24h" };
    const def = defaultWindow(firstDay, lastDay);
    if (w.from === def.from && w.to === def.to) return {};
    if (w.from === firstDay && w.to === lastDay) return { last: "all" };
    return { from: w.from, to: w.to };
  };

  // The line a person adds under `login_overrides` in config/affiliations.yml to declare their company: `login: Company  # Name`.
  // A company that YAML would misread (a colon or # followed by a space, a leading symbol, a bare number or word like "no") is quoted.
  const yamlScalar = s => /^[^\p{L}\p{N}]|:\s|\s#|:$|^(true|false|yes|no|null|on|off|y|n)$|^[\d.+-]+$/iu.test(s) ? JSON.stringify(s) : s;
  const affiliationLine = (login, company, name) => {
    const one = s => String(s || "").replace(/\s+/g, " ").trim();
    return `${yamlScalar(one(login))}: ${yamlScalar(one(company) || "Company")}  # ${one(name) || one(login)}`;  // a login like 0123 or no is quoted too, or YAML would not read it as text
  };

  return { affiliationLine, countedKinds, UNKNOWN, UNKNOWN_COUNTRY, DEFAULT_DAYS, defaultWindow, parseWindow, checkWindow, windowParams, FIELDS, responsiveness, prList, ageLabel, median, percentile, MIN_FOR_SLOW, addDays, factor, leaders, health, concentration, repoMatch, repoCount, peopleByMonth, latestRetention, newcomers, active, momentum, compute, kpis, days, previous, topCompanies, pctLabel };
})();
if (typeof module !== "undefined") module.exports = DevStats;
