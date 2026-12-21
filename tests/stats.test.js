// SPDX-FileCopyrightText: Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
// SPDX-License-Identifier: Apache-2.0
// Run with: node --test tests/
const test = require("node:test"), assert = require("node:assert");
const DevStats = require("../site/stats.js");

test("factor is the fewest items that reach half of the total", () => {
  assert.strictEqual(DevStats.factor([50, 30, 20]), 1);       // the first one is exactly half
  assert.strictEqual(DevStats.factor([40, 30, 30]), 2);
  assert.strictEqual(DevStats.factor([1, 1, 1, 1]), 2);       // 2 of 4 is exactly half
  assert.strictEqual(DevStats.factor([5]), 1);
});

test("factor ignores zeros and empty input", () => {
  assert.strictEqual(DevStats.factor([0, 0, 10]), 1);
  assert.strictEqual(DevStats.factor([]), 0);
  assert.strictEqual(DevStats.factor([0, 0]), 0);
  assert.strictEqual(DevStats.factor(new Map([["a", 3], ["b", 1]]).values()), 1);  // any iterable works
});

// two repos: in "a" alice (NVIDIA) does most; in "b" bob (Acme) and carol (no company) split it
const data = {
  generated: "2026-01-31T00:00:00Z", counted: ["pr"],
  companies: [{ company: "NVIDIA", internal: true }, { company: "Acme", internal: false }],
  contributors: [{ company: "NVIDIA" }, { company: "Acme" }, { company: DevStats.UNKNOWN }],
  repos: [{ name: "a" }, { name: "b" }],
  activity: { kinds: ["pr"], repos: ["a", "b"] },
};
const rows = [[0, 0, "2026-01-10", 8], [1, 0, "2026-01-11", 2], [1, 1, "2026-01-12", 5], [2, 1, "2026-01-13", 5]];

test("factors for the whole portfolio and for one repo", () => {
  const win = { from: "2026-01-01", to: "2026-01-31" };
  const all = DevStats.kpis(data, DevStats.compute(data, rows, win, null), null);
  assert.strictEqual(all.bus_factor, 2);       // alice 8, bob 7, carol 5 of 20: alice alone is only 40%
  assert.strictEqual(all.elephant_factor, 1);  // NVIDIA 8 and Acme 7; unaffiliated (5) is not a company, so half is 7.5 and NVIDIA alone reaches it
  const one = DevStats.kpis(data, DevStats.compute(data, rows, win, "b"), "b");
  assert.strictEqual(one.bus_factor, 1);       // bob and carol 5 each: bob alone is half
  assert.strictEqual(one.elephant_factor, 1);  // only Acme counts
});

test("the repositories list has a factor for every repo, whichever repo is selected", () => {
  const win = { from: "2026-01-01", to: "2026-01-31" };
  for (const sel of [null, "a"]) {
    const R = DevStats.compute(data, rows, win, sel), by = Object.fromEntries(R.repos.map(r => [r.name, r]));
    assert.strictEqual(by.a.bus_factor, 1);        // alice 8 of 10
    assert.strictEqual(by.a.elephant_factor, 1);   // NVIDIA 8 of 10
    assert.strictEqual(by.b.bus_factor, 1);
    assert.strictEqual(by.b.elephant_factor, 1);
  }
});

test("leaders names the people and companies behind each factor, with their shares", () => {
  const win = { from: "2026-01-01", to: "2026-01-31" }, H = DevStats.health(DevStats.compute(data, rows, win, null));
  assert.strictEqual(H.bus.count, 2);
  assert.deepStrictEqual(H.bus.top.map(p => [p.company, p.pct]), [["NVIDIA", 40], ["Acme", 35]]);  // 8 and 7 of 20
  assert.strictEqual(H.bus.pct, 75);
  assert.deepStrictEqual(H.elephant.top.map(c => [c.name, c.pct]), [["NVIDIA", 53]]);  // 8 of the 15 that companies contributed
  assert.strictEqual(H.elephant.pct, 53);
  assert.deepStrictEqual(DevStats.leaders([]), { count: 0, pct: 0, total: 0, top: [] });
});

test("with only unaffiliated contributions the elephant factor is 0 but the bus factor is not", () => {
  const win = { from: "2026-01-01", to: "2026-01-31" }, H = DevStats.health(DevStats.compute(data, [[2, 1, "2026-01-13", 10]], win, null));
  assert.strictEqual(H.bus.count, 1);
  assert.strictEqual(H.elephant.count, 0);
});

// months: alice active in Jan and Feb, bob only in Feb, carol (unaffiliated) only in Mar
const prow = [[0, 0, "2026-01-10", 3], [0, 0, "2026-02-03", 2], [1, 0, "2026-02-05", 4], [2, 1, "2026-03-09", 1]];
const pm = { ...data, window: { since: "2026-01-01" }, activity: { ...data.activity, rows: prow } };

test("peopleByMonth counts active people, new versus returning, and retention", () => {
  const M = DevStats.peopleByMonth(pm, prow, { from: "2026-01-01", to: "2026-03-31" }, null);
  assert.deepStrictEqual(M.map(m => [m.month, m.total, m.fresh, m.returning, m.baseline]), [["2026-01", 1, 0, 0, true], ["2026-02", 2, 1, 1, false], ["2026-03", 1, 1, 0, false]]);
  assert.deepStrictEqual([M[1].nv, M[1].ext, M[2].una], [1, 1, 1]);
  assert.deepStrictEqual([M[1].previous, M[1].retained, M[2].previous, M[2].retained], [1, 1, 2, 0]);  // Feb: alice came back; Mar: nobody from Feb did
});

test("peopleByMonth uses the whole history for who is new, and follows the repo", () => {
  const late = DevStats.peopleByMonth(pm, prow, { from: "2026-02-01", to: "2026-03-31" }, null);
  assert.strictEqual(late[0].returning, 1);  // alice started in January, before this window
  const onlyB = DevStats.peopleByMonth(pm, prow, { from: "2026-01-01", to: "2026-03-31" }, "b");
  assert.deepStrictEqual(onlyB.map(m => [m.month, m.total]), [["2026-01", 0], ["2026-02", 0], ["2026-03", 1]]);  // every month of the window, empty ones too
});

test("momentum compares with the previous window and not before the data", () => {
  const rowsM = [[0, 0, "2026-01-05", 1], [0, 0, "2026-01-12", 1], [1, 0, "2026-01-20", 1], [0, 0, "2026-01-25", 1], [0, 0, "2026-01-28", 1]];
  const dm = { ...data, activity: { ...data.activity, rows: rowsM } };
  const win = { from: "2026-01-21", to: "2026-01-31" }, R = DevStats.compute(dm, rowsM, win, null);
  const m = DevStats.momentum(dm, rowsM, win, null, [], R);
  assert.strictEqual(m.now, 1); assert.strictEqual(m.previous, 2); assert.strictEqual(m.change, -50); assert.strictEqual(m.days, 11);
  const all = { from: "2026-01-01", to: "2026-01-31" };
  assert.strictEqual(DevStats.momentum(dm, rowsM, all, null, [], DevStats.compute(dm, rowsM, all, null)).previous, null);
});

test("peopleByMonth can be limited to some groups of people, and retention follows", () => {
  const ext = DevStats.peopleByMonth(pm, prow, { from: "2026-01-01", to: "2026-03-31" }, null, new Set(["ext"]));
  assert.deepStrictEqual(ext.map(m => [m.month, m.total, m.fresh, m.baseline]), [["2026-01", 0, 0, true], ["2026-02", 1, 1, false], ["2026-03", 0, 0, false]]);  // only bob (Acme): new in February, and the data starts in January
  assert.ok(DevStats.peopleByMonth(pm, prow, { from: "2026-01-01", to: "2026-03-31" }, null, new Set()).every(m => m.total === 0));
});

const withRows = (rows, extra = {}) => ({ ...data, window: { since: "2026-01-01" }, activity: { ...data.activity, rows }, ...extra });

test("retention uses whole months, so a window that starts mid-month does not distort it", () => {
  // alice is active in February and on March 1 (before the window); bob on March 20 (inside it)
  const d = withRows([[0, 0, "2026-02-03", 1], [0, 0, "2026-03-01", 1], [1, 0, "2026-03-20", 1]]);
  const [mar] = DevStats.peopleByMonth(d, d.activity.rows, { from: "2026-03-15", to: "2026-03-31" }, null);
  assert.strictEqual(mar.total, 1);  // only bob is in the window, so the bars show him
  assert.deepStrictEqual([mar.previous, mar.retained], [1, 1]);  // but alice's return in March still counts
});

test("a month with nobody is listed, with zero retention", () => {
  const d = withRows([[0, 0, "2026-01-10", 1], [0, 0, "2026-02-10", 1]]);
  const M = DevStats.peopleByMonth(d, d.activity.rows, { from: "2026-01-01", to: "2026-03-31" }, null), mar = M[2];
  assert.deepStrictEqual(M.map(m => m.month), ["2026-01", "2026-02", "2026-03"]);
  assert.deepStrictEqual([mar.total, mar.previous, mar.retained], [0, 1, 0]);
});

test("the first month of the data comes from the data start, not the first counted contribution", () => {
  // issue comments are not counted: January has only those, February has the first counted contribution
  const d = { ...withRows([[0, 0, "2026-01-10", 0, 5], [0, 0, "2026-02-03", 2, 0]]), counted: ["pr"], activity: { kinds: ["pr", "issue_comment"], repos: ["a", "b"], rows: [[0, 0, "2026-01-10", 0, 5], [0, 0, "2026-02-03", 2, 0]] }, window: undefined };
  const [jan, feb] = DevStats.peopleByMonth(d, d.activity.rows, { from: "2026-01-01", to: "2026-02-28" }, null);
  assert.deepStrictEqual([jan.baseline, jan.total], [true, 0]);
  assert.deepStrictEqual([feb.baseline, feb.fresh], [false, 1]);  // alice is new in February
});

test("new means new to the data, whichever repository is selected", () => {
  // alice is active in repository a in January and in repository b in March; selecting b must not make her new
  const d = withRows([[0, 0, "2026-01-10", 1], [0, 1, "2026-03-09", 1], [2, 1, "2026-03-12", 1]]);
  const M = DevStats.peopleByMonth(d, d.activity.rows, { from: "2026-01-01", to: "2026-03-31" }, "b"), mar = M[2];
  assert.deepStrictEqual([mar.total, mar.fresh, mar.returning], [2, 1, 1]);  // carol is new, alice is returning
});

test("latestRetention takes the latest complete month and does not fall back to an older one", () => {
  const m = (month, previous, retained) => ({ month, previous_month: "x", previous, retained });
  const gen = "2026-04-10T00:00:00Z";
  assert.strictEqual(DevStats.latestRetention([m("2026-02", 1, 1), m("2026-03", 4, 2)], gen).pct, 50);
  assert.strictEqual(DevStats.latestRetention([m("2026-02", 1, 1), m("2026-03", 0, 0)], gen), null);  // nobody the month before, so no percentage
  assert.strictEqual(DevStats.latestRetention([m("2026-04", 3, 3)], gen), null);  // April is not complete yet
  assert.strictEqual(DevStats.latestRetention([], gen), null);
});

test("newcomers are people whose first contribution in all the data falls in the window, never in the first month", () => {
  // alice starts in January (the first month of the data), bob in February in repo a, carol in March in repo b
  const d = withRows([[0, 0, "2026-01-10", 1], [0, 0, "2026-03-02", 2], [1, 0, "2026-02-05", 1], [1, 1, "2026-03-03", 1], [2, 1, "2026-03-09", 4]]);
  const all = DevStats.newcomers(d, { from: "2026-01-01", to: "2026-03-31" }, null);
  assert.deepStrictEqual(all.list.map(n => [n.first, n.repo, n.company, n.contributions]), [["2026-03-09", "b", DevStats.UNKNOWN, 4], ["2026-02-05", "a", "Acme", 2]]);
  assert.deepStrictEqual([all.count, all.nv, all.ext, all.una, all.previous], [2, 0, 1, 1, null]);  // alice is not new in the data's first month
  const mar = DevStats.newcomers(d, { from: "2026-03-01", to: "2026-03-31" }, null);
  assert.deepStrictEqual([mar.count, mar.previous], [1, 1]);  // bob came the month before
  assert.strictEqual(DevStats.newcomers(d, { from: "2026-03-01", to: "2026-03-31" }, "a").count, 0);  // carol only worked in b; bob is not new in March
  assert.strictEqual(DevStats.newcomers(d, { from: "2026-02-01", to: "2026-03-31" }, "b").list[0].first, "2026-03-09");
});

test("newcomers: a person who first appears in another repo is listed for the selected repo with their first repo", () => {
  const d = withRows([[2, 0, "2026-01-05", 1], [0, 0, "2026-02-10", 1], [0, 1, "2026-03-10", 3]]);
  const n = DevStats.newcomers(d, { from: "2026-02-01", to: "2026-03-31" }, "b");
  assert.deepStrictEqual(n.list.map(x => [x.first, x.repo, x.contributions]), [["2026-02-10", "a", 3]]);  // first in a, and the 3 are the ones in b
});

test("the summary card escapes percentage labels such as <1%", () => {
  const pulse = require("../tools/pulse.js");
  // 300 NVIDIA people and one external person, all new in the last 30 days: the external share is under 1%
  const people = [...Array(300).keys()].map(() => ({ company: "NVIDIA" })).concat([{ company: "Acme" }]);
  const d = { ...data, generated: "2026-03-31T00:00:00Z", window: { since: "2026-01-01" }, contributors: people,
    activity: { kinds: ["pr"], repos: ["a", "b"], rows: people.map((_, i) => [i, 0, "2026-03-20", 1]) } };
  const svg = pulse.card(pulse.pulse(d));
  assert.ok(svg.includes("&lt;1%"));
  assert.ok(!svg.includes("<1%"));
});

test("the summary card shows the typical first reply to External PRs, and the refresh time in Pacific", () => {
  const pulse = require("../tools/pulse.js");
  // minutes after 2026-03-01: [contributor, repo, opened, state (0 open, 1 merged, 2 closed), minutes to merge, minutes to first reply, number]
  const prs = { base: "2026-03-01T00:00:00Z", open: [[1, 3, "Stuck", "https://x/3"]], rows: [
    [0, 0, 27360, 1, 1440, 60, 1],   // NVIDIA, answered in an hour
    [1, 0, 28800, 1, 7200, 600, 2],  // Acme, answered in 10 hours
    [1, 1, 30240, 0, -1, -1, 3],     // Acme, still open with no reply
  ] };
  // generated at 03:30 UTC on April 1, which is the evening of March 31 in Pacific time
  const d = { ...data, generated: "2026-04-01T03:30:00Z", window: { since: "2026-01-01" }, prs,
    activity: { kinds: ["pr"], repos: ["a", "b"], as_of: "2026-04-01T00:00:00Z", rows: [[0, 0, "2026-03-20", 1], [1, 0, "2026-03-25", 1]] } };
  const p = pulse.pulse(d), ph = p.windows.all.pr_handling, svg = pulse.card(p, "all");
  assert.deepStrictEqual(ph.external, { opened: 2, median_first_reply_minutes: 600, no_response: 1 });
  assert.deepStrictEqual([ph.nvidia.opened, ph.nvidia.median_first_reply_minutes], [1, 60]);
  assert.ok(svg.includes("typical first reply, External PRs"));
  assert.ok(svg.includes("10 h"));
  assert.ok(svg.includes("NVIDIA 1 h · 50% of External PRs had no response"));
  assert.ok(svg.includes("refreshed Mar 31, 2026, 08:30 PM PDT"));
  // some ICU versions put a narrow no-break space before PM: the card still has plain spaces
  const real = Date.prototype.toLocaleString;
  Date.prototype.toLocaleString = function (...a) { return real.apply(this, a).replace(" PM", " PM"); };
  let odd;
  try { odd = pulse.card(p, "all"); } finally { Date.prototype.toLocaleString = real; }
  assert.ok(odd.includes("refreshed Mar 31, 2026, 08:30 PM PDT") && !odd.includes(" "));
  assert.ok(!svg.includes("refreshed 2026-04-01"));
  const none = pulse.pulse({ ...d, prs: { base: null, rows: [], open: [] } });   // data without PR times: no row and no pr_handling
  assert.strictEqual(none.windows.all.pr_handling, undefined);
  assert.ok(!pulse.card(none, "all").includes("typical first reply"));
});

// how concentrated the work is: people ranked by contributions, split by kind of company
const concData = {
  companies: [{ company: "NVIDIA", internal: true }, { company: "Acme", internal: false }, { company: "Globex", internal: false }],
};
const concPeople = (list) => ({ people: list.map(([contributions, company], i) => ({ contributions, company, login: "p" + i, repos: [] })) });

test("concentration by contributions: the fewest people who reach the share", () => {
  const R = concPeople([[50, "NVIDIA"], [30, "Acme"], [20, DevStats.UNKNOWN]]);
  const at = pct => DevStats.concentration(R, concData, "contributions", pct);
  assert.strictEqual(at(50).count, 1);                      // the first one is exactly half
  assert.strictEqual(at(51).count, 2);
  assert.strictEqual(at(100).count, 3);
  assert.strictEqual(at(10).contributions, 50);             // the people who reach it, and what they made together
  const withCompanies = { ...R, companies: [] };               // health() also reads the companies, which it does not need here
  assert.strictEqual(at(50).count, DevStats.health(withCompanies).bus.count);  // 50% is the bus factor
});

test("concentration by contributors: the busiest share of the people who contributed", () => {
  const R = concPeople([[9, "NVIDIA"], [8, "NVIDIA"], [7, "Acme"], [6, "Acme"], [5, DevStats.UNKNOWN], [4, DevStats.UNKNOWN], [3, "Globex"], [2, "Globex"], [1, "Globex"], [1, "Globex"], [0, "Globex"]]);
  const at = pct => DevStats.concentration(R, concData, "contributors", pct);
  assert.strictEqual(at(100).people, 10);                   // the person with no contributions is not counted
  assert.strictEqual(at(10).count, 1);
  assert.strictEqual(at(25).count, 3);                      // 2.5 people rounds up: a share of people is never less than asked
  assert.strictEqual(at(100).count, 10);
  assert.strictEqual(at(1).count, 1);                       // always at least one person
});

test("concentration splits the set and names its companies, not the people with no company", () => {
  const R = concPeople([[40, "NVIDIA"], [30, "NVIDIA"], [20, "Acme"], [6, DevStats.UNKNOWN], [4, "Globex"]]);
  const c = DevStats.concentration(R, concData, "contributors", 100);
  assert.deepStrictEqual(c.groups, { nv: 2, ext: 2, una: 1 });
  assert.deepStrictEqual(c.companies, [{ name: "NVIDIA", count: 2 }, { name: "Acme", count: 1 }, { name: "Globex", count: 1 }]);
});

test("concentration of an empty window is empty", () => {
  const c = DevStats.concentration(concPeople([[0, "NVIDIA"]]), concData, "contributions", 50);
  assert.strictEqual(c.count, 0);
  assert.strictEqual(DevStats.concentration(concPeople([]), concData, "contributors", 50).count, 0);
});

test("a list of repos is a scope: its repos count, unknown names are dropped, and nothing known means everything", () => {
  const d = { ...data, repos: [{ name: "a" }, { name: "b" }, { name: "c" }], groups: [] };
  assert.deepStrictEqual([0, 1, 2].map(DevStats.repoMatch(d, ["a", "c"])), [true, false, true]);
  assert.deepStrictEqual([0, 1, 2].map(DevStats.repoMatch(d, ["b", "nope"])), [false, true, false]);
  assert.strictEqual(DevStats.repoMatch(d, ["nope"]), null);
  assert.strictEqual(DevStats.repoMatch(d, []), null);
  assert.deepStrictEqual([["a", "c"], ["a"], ["nope"]].map(s => DevStats.repoCount(d, s)), [2, 1, 3]);
});

test("a group scope covers its repos, a repo scope one repo, and an unknown scope everything", () => {
  const d = { ...data, repos: [{ name: "a" }, { name: "b" }, { name: "c" }], groups: [{ name: "Ab", repos: ["a", "b"] }, { name: "Gone", repos: [] }] };
  const m = DevStats.repoMatch(d, "group:Ab");
  assert.deepStrictEqual([0, 1, 2].map(m), [true, true, false]);
  assert.deepStrictEqual([0, 1, 2].map(DevStats.repoMatch(d, "b")), [false, true, false]);
  assert.strictEqual(DevStats.repoMatch(d, null), null);
  assert.strictEqual(DevStats.repoMatch(d, "group:Nope"), null);   // a group that is not there is ignored, as an unknown repo is
  assert.strictEqual(DevStats.repoMatch(d, "group:Gone"), null);
  assert.strictEqual(DevStats.repoMatch(d, "zzz"), null);
  assert.deepStrictEqual([null, "a", "group:Ab"].map(s => DevStats.repoCount(d, s)), [3, 1, 2]);
});

test("the numbers for a group are those of its repos together", () => {
  const win = { from: "2026-01-01", to: "2026-01-31" };
  const d = { ...data, activity: { ...data.activity, rows }, groups: [{ name: "Both", repos: ["a", "b"] }, { name: "OnlyB", repos: ["b"] }] };
  const both = DevStats.compute(d, rows, win, "group:Both"), all = DevStats.compute(d, rows, win, null);
  assert.deepStrictEqual(both.people.map(p => p.contributions), all.people.map(p => p.contributions));
  const onlyB = DevStats.compute(d, rows, win, "group:OnlyB"), b = DevStats.compute(d, rows, win, "b");
  assert.deepStrictEqual(onlyB.people.map(p => [p.company, p.contributions]), b.people.map(p => [p.company, p.contributions]));
  assert.strictEqual(DevStats.kpis(d, onlyB, "group:OnlyB").repositories, 1);
  assert.strictEqual(DevStats.kpis(d, both, "group:Both").repositories, 2);
  assert.deepStrictEqual(DevStats.newcomers(d, win, "group:OnlyB").count, DevStats.newcomers(d, win, "b").count);
});

test("newcomers in a group are those who contributed to its repos", () => {
  // alice starts in January (the baseline month); bob's first work, in February, is in b; carol's is in a
  const nr = [[0, 0, "2026-01-10", 1], [1, 1, "2026-02-05", 3], [2, 0, "2026-02-06", 2]];
  const d = { ...data, activity: { ...data.activity, rows: nr }, groups: [{ name: "OnlyB", repos: ["b"] }, { name: "OnlyA", repos: ["a"] }] };
  const win = { from: "2026-02-01", to: "2026-02-28" };
  assert.strictEqual(DevStats.newcomers(d, win, null).count, 2);
  const g = DevStats.newcomers(d, win, "group:OnlyB");
  assert.strictEqual(g.count, 1);
  assert.deepStrictEqual(g.list.map(n => n.repo), ["b"]);
  assert.strictEqual(DevStats.newcomers(d, win, "group:OnlyA").count, 1);
});

test("countries are counted for the people in the window and scope, and only when the data has them", () => {
  const win = { from: "2026-01-01", to: "2026-01-31" };
  assert.deepStrictEqual(DevStats.compute(data, rows, win, null).countries, []);  // older data without countries: nothing to show
  const d = { ...data, contributors: [{ ...data.contributors[0], country: "India" }, { ...data.contributors[1], country: "India" }, { ...data.contributors[2], country: null }] };
  const by = R => Object.fromEntries(R.countries.map(c => [c.country, c]));
  const all = by(DevStats.compute(d, rows, win, null));
  assert.deepStrictEqual([all.India.contributors, all.India.contributions, all.India.nvidia, all.India.other_company], [2, 15, 1, 1]);  // alice (NVIDIA) 8 and bob (Acme) 7
  assert.deepStrictEqual([all.Unknown.contributors, all.Unknown.no_company, all.Unknown.contributions], [1, 1, 5]);                      // carol: no country known
  const inB = by(DevStats.compute(d, rows, win, "b"));  // repo b: bob and carol
  assert.deepStrictEqual([inB.India.contributors, inB.Unknown.contributors, inB.India.nvidia], [1, 1, 0]);
  assert.deepStrictEqual(DevStats.compute(d, rows, { from: "2026-02-01", to: "2026-02-28" }, null).countries, []);  // nobody active in the window
});

test("responsiveness: first reply, merge time and open PRs per kind of author", () => {
  // minutes after 2026-01-01: [contributor, repo, opened, state (0 open, 1 merged, 2 closed), minutes to merge, minutes to first reply, number if open]
  const prs = { base: "2026-01-01T00:00:00Z", open: [[0, 9, "Add a thing", "https://x/9"], [1, 7, "Old one", "https://x/7"]], rows: [
    [0, 0, 1440, 1, 1440, 60, 1],     // alice (NVIDIA), merged after a day, answered in an hour
    [1, 0, 2880, 1, 7200, 600, 2],    // bob (Acme), merged after 5 days, answered in 10 hours
    [1, 1, 4320, 2, -1, 5000, 3],    // bob, closed without a merge, answered after more than 2 days
    [2, 1, 5760, 0, -1, -1, 7],       // carol (no company), still open after 27 days, never answered
    [1, 0, 43200, 0, -1, 30, 9],      // bob, opened a day before the data, open, answered
  ] };
  const d = { ...data, prs, repos: [{ name: "a" }, { name: "b" }], activity: { ...data.activity, as_of: "2026-02-01T00:00:00Z" }, groups: [{ name: "OnlyB", repos: ["b"] }] };
  const win = { from: "2026-01-01", to: "2026-01-31" }, R = DevStats.responsiveness(d, win, null), W = R.window;
  assert.deepStrictEqual([W.all.opened, W.all.replied, W.all.merged, W.all.closed, W.all.stillOpen], [5, 4, 2, 1, 2]);   // opened = merged + closed without a merge + still open
  assert.deepStrictEqual([W.all.closedNoReply, W.all.openNoReply, W.una.openNoReply, W.ext.openNoReply], [0, 1, 1, 0]);   // carol's open PR has had no reply
  assert.deepStrictEqual([W.nv.opened, W.nv.medianReply, W.nv.medianMerge], [1, 60, 1440]);
  assert.deepStrictEqual([W.ext.opened, W.ext.replied, W.ext.merged, W.ext.medianReply, W.ext.medianMerge], [3, 3, 1, 600, 7200]);  // median of 30, 600 and 5000
  assert.deepStrictEqual([W.una.opened, W.una.replied, W.una.medianReply], [1, 0, null]);
  assert.strictEqual(R.previous, null);                              // December is before the data starts
  assert.deepStrictEqual(R.open.bands.map(b => [b.label, b.ext, b.una, b.all]), [["Under 7 days", 1, 0, 1], ["7 to 30 days", 0, 1, 1], ["30 to 90 days", 0, 0, 0], ["Over 90 days", 0, 0, 0]]);
  assert.strictEqual(R.open.total, 2);
  // how long the open PRs have been open, in days: bob's is 1 day old, carol's 27; nobody from NVIDIA has one open
  assert.deepStrictEqual(R.open.age, { nv: { count: 0, median: null, oldest: null }, ext: { count: 1, median: 1, oldest: 1 }, una: { count: 1, median: 27, oldest: 27 }, all: { count: 2, median: 14, oldest: 27 } });
  assert.deepStrictEqual(R.open.oldestExternal.map(p => [p.repo, p.number, p.title, p.days, p.replied]), [["a", 9, "Add a thing", 1, true]]);  // external ones only
  assert.strictEqual(DevStats.responsiveness(d, win, "b").window.ext.opened, 1);                  // one repo
  assert.strictEqual(DevStats.responsiveness(d, win, "group:OnlyB").open.total, 1);                // one group
  assert.strictEqual(DevStats.responsiveness(d, null, null).window, null);                          // a window of hours has none
  assert.strictEqual(DevStats.responsiveness({ ...d, prs: { base: null, rows: [], open: [] } }, win, null), null);  // data without PR times
  assert.strictEqual(DevStats.responsiveness(data, win, null), null);                               // older data
  const later = DevStats.responsiveness(d, { from: "2026-01-04", to: "2026-01-31" }, null);          // the 28 days before start 2025-12-07: not covered
  assert.strictEqual(later.previous, null);
  assert.strictEqual(W.ext.slowReply, null);                          // three PRs are too few to call a slowest tenth
  assert.strictEqual(DevStats.median([5, 1, 3]), 3);
  assert.strictEqual(DevStats.median([4, 1, 3, 2]), 2.5);
});

test("the slowest tenth is shown only with enough PRs, and its list is the PRs at or above it", () => {
  const mk = n => ({ base: "2026-01-01T00:00:00Z", open: [], rows: Array.from({ length: n }, (_, i) => [1, 0, 1440 * (i % 28), 1, (i + 1) * 100, (i + 1) * 10, i + 1]) });  // n PRs by bob (Acme): reply (i+1)*10 min, merge (i+1)*100 min
  const d = n => ({ ...data, prs: mk(n), repos: [{ name: "a", url: "https://github.com/o/a" }], activity: { ...data.activity, as_of: "2026-02-01T00:00:00Z" } });
  const win = { from: "2026-01-01", to: "2026-01-31" };
  const R = DevStats.responsiveness(d(25), win, null).window.ext;
  assert.deepStrictEqual([R.slowReply, R.slowMerge], [230, 2300]);     // the 90th percentile of 10, 20 ... 250 and of 100, 200 ... 2,500
  const reply = DevStats.prList(d(25), win, null, "ext", "slowreply"), merge = DevStats.prList(d(25), win, null, "ext", "slowmerge");
  assert.deepStrictEqual(reply.rows.map(r => r.reply), [250, 240, 230]);   // slowest first
  assert.deepStrictEqual(merge.rows.map(r => r.merge), [2500, 2400, 2300]);
  assert.strictEqual(reply.rows[0].url, "https://github.com/o/a/pull/25");
  assert.strictEqual(DevStats.responsiveness(d(19), win, null).window.ext.slowReply, null);   // below MIN_FOR_SLOW
  assert.deepStrictEqual(DevStats.prList(d(19), win, null, "ext", "slowreply"), { total: 0, rows: [] });
  assert.strictEqual(DevStats.percentile([5, 1, 3, 2, 4], 90), 5);
  assert.strictEqual(DevStats.percentile([], 90), null);
});

test("the PR lists agree with the counts in the table", () => {
  const prs = { base: "2026-01-01T00:00:00Z", open: [[0, 9, "Add a thing", "https://x/9"], [1, 7, "Old one", "https://x/7"]], rows: [
    [0, 0, 1440, 1, 1440, 60, 1], [1, 0, 2880, 1, 7200, 600, 2], [1, 1, 4320, 2, -1, 5000, 3], [2, 1, 5760, 0, -1, -1, 7], [1, 0, 43200, 0, -1, 30, 9], [0, 1, 20000, 1, 90, -1, 4],
    [1, 0, 30000, 2, -1, -1, 5],      // bob (Acme), closed without a merge and without a word
  ] };
  const d = { ...data, prs, repos: [{ name: "a", url: "https://github.com/o/a" }, { name: "b", url: "https://github.com/o/b" }], activity: { ...data.activity, as_of: "2026-02-01T00:00:00Z" } };
  const win = { from: "2026-01-01", to: "2026-01-31" }, R = DevStats.responsiveness(d, win, null);
  for (const k of ["nv", "ext", "una", "all"]) {
    const W = R.window[k], n = what => DevStats.prList(d, win, null, k, what).total;
    assert.deepStrictEqual([n("opened"), n("replied"), n("merged"), n("closed"), n("stillopen"), n("closednoreply"), n("opennoreply"), n("noresponse")], [W.opened, W.replied, W.merged, W.closed, W.stillOpen, W.closedNoReply, W.openNoReply, W.closedNoReply + W.openNoReply], k);
    assert.strictEqual(W.merged + W.closed + W.stillOpen, W.opened, k + " adds up");
    R.open.bands.forEach((b, i) => assert.strictEqual(DevStats.prList(d, win, null, k, "open" + i).total, b[k], `${k} band ${i}`));
    const every = DevStats.prList(d, win, null, k, "openall");   // the list behind the Oldest row: every open PR, the longest-open first
    assert.strictEqual(every.total, R.open.age[k].count, k + " open PRs");
    assert.strictEqual(every.total, R.open.bands.reduce((a, b) => a + b[k], 0), k + " open PRs add up over the bands");
    if (every.total) assert.strictEqual(every.rows[0].days, R.open.age[k].oldest, k + " the first one is the oldest");
  }
  const una = DevStats.prList(d, win, null, "una", "open1").rows[0];     // carol's open PR: 27 days, title from the open list
  assert.deepStrictEqual([una.repo, una.number, una.title, una.opened, una.status, Math.round(una.days)], ["b", 7, "Old one", "2026-01-05", "open", 27]);
  assert.strictEqual(DevStats.prList(d, win, null, "nv", "merged").rows.map(r => r.number).join(), "4,1");   // newest first; no title for a merged PR
  assert.strictEqual(DevStats.prList(d, win, null, "all", "opennoreply").rows[0].number, 7);                  // open with no reply
  assert.deepStrictEqual(DevStats.prList(d, win, null, "ext", "closednoreply").rows.map(r => [r.number, r.status]), [[5, "closed"]]);
  assert.deepStrictEqual(DevStats.prList(d, win, null, "ext", "noresponse").rows.map(r => [r.number, r.status]), [[5, "closed"]]);   // closed with no reply; merged PRs without a comment are not in it
  assert.deepStrictEqual(DevStats.prList(d, win, null, "una", "noresponse").rows.map(r => [r.number, r.status]), [[7, "open"]]);      // carol's open PR with no reply
  assert.strictEqual(R.window.ext.closedNoReply, 1);                                                          // bob's PR 5
  assert.deepStrictEqual([...new Set(DevStats.prList(d, win, null, "all", "closed").rows.map(r => r.status))], ["closed"]);
  assert.deepStrictEqual([...new Set(DevStats.prList(d, win, null, "all", "stillopen").rows.map(r => r.status))], ["open"]);
  assert.strictEqual(Math.round(R.window.una.oldestNoReply), 27);                                              // carol's open PR, unanswered for 27 days
  assert.strictEqual(R.window.ext.oldestNoReply, 0);                                                           // nobody external is waiting
  assert.strictEqual(DevStats.prList(d, win, "b", "all", "opened").total, 3);                                // one repo
  assert.strictEqual(DevStats.prList(d, null, null, "all", "opened").total, 0);                              // a window of hours has no lists, but open PRs do
  assert.strictEqual(DevStats.prList(d, null, null, "all", "open0").total, R.open.bands[0].all);
});

test("an age in a table never reads 0 for an open PR, so its cell stays clickable", () => {
  assert.strictEqual(DevStats.ageLabel(668.44), "668.4");
  assert.strictEqual(DevStats.ageLabel(16), "16");
  assert.strictEqual(DevStats.ageLabel(0.05), "0.1");
  assert.strictEqual(DevStats.ageLabel(0.04), "<0.1");    // would round to "0", which the table treats as no PRs
  assert.strictEqual(DevStats.ageLabel(0), "<0.1");       // a PR opened after the data was fetched is clamped to age 0
});

test("the previous window is covered from where collection starts, not from the first PR", () => {
  // collection starts on 2026-01-01 but the first PR is on the 22nd; the window of 27 Jan to 2 Feb has the week of 20 to 26 Jan before it
  const prs = { base: "2026-01-22T00:00:00Z", open: [], rows: [[0, 0, 0, 1, 100, 10, 1], [0, 0, 6 * 1440, 1, 100, 20, 2]] };
  const d = { ...data, prs, window: { since: "2026-01-01" }, repos: [{ name: "a" }], activity: { ...data.activity, as_of: "2026-02-10T00:00:00Z" } };
  const R = DevStats.responsiveness(d, { from: "2026-01-29", to: "2026-02-04" }, null);
  assert.strictEqual(R.previous.all.opened, 2);                       // 22 to 28 Jan: both PRs are in it
  assert.ok(DevStats.responsiveness(d, { from: "2026-01-08", to: "2026-01-14" }, null).previous);   // 1 to 7 Jan: a quiet week, but collected
  assert.strictEqual(DevStats.responsiveness(d, { from: "2026-01-01", to: "2026-01-07" }, null).previous, null);  // before collection started
  const noSince = { ...d, window: undefined };                        // no start date in the data: fall back to the first PR
  assert.strictEqual(DevStats.responsiveness(noSince, { from: "2026-01-29", to: "2026-02-04" }, null).previous.all.opened, 2);
  assert.strictEqual(DevStats.responsiveness(noSince, { from: "2026-01-08", to: "2026-01-14" }, null).previous, null);
});

test("a PR opened after the data was fetched does not break the open PR bands", () => {
  // as_of is the 10th; this open PR was opened on the 11th, so its age is below zero; the other is a day old
  const prs = { base: "2026-02-01T00:00:00Z", open: [[0, 7, "From the future", "https://x/7"]], rows: [[1, 0, 10 * 1440 + 600, 0, -1, -1, 7], [1, 0, 8 * 1440, 0, -1, -1, 8]] };
  const d = { ...data, prs, repos: [{ name: "a", url: "https://github.com/o/a" }], activity: { ...data.activity, as_of: "2026-02-10T00:00:00Z" } };
  const R = DevStats.responsiveness(d, { from: "2026-02-01", to: "2026-02-28" }, null);
  assert.deepStrictEqual(R.open.bands.map(b => b.ext), [2, 0, 0, 0]);   // both under 7 days; the odd one is counted as the youngest
  assert.strictEqual(R.open.total, 2);
  assert.strictEqual(DevStats.prList(d, null, null, "ext", "open0").total, 2);   // and it is in the same list
  assert.deepStrictEqual(DevStats.prList(d, null, null, "ext", "open0").rows.map(r => r.days >= 0), [true, true]);
});

test("a group is rolled up with its people and companies counted once", () => {
  const win = { from: "2026-01-01", to: "2026-01-31" };
  const d = { ...data, groups: [{ name: "Both", repos: ["a", "b"] }, { name: "OnlyB", repos: ["b"] }] };
  const R = DevStats.compute(d, rows, win, null), g = Object.fromEntries(R.groups.map(x => [x.name, x]));
  assert.strictEqual(g.Both.contributors, 3);          // bob works in both repos and is one person
  assert.strictEqual(g.Both.repos, 2);
  assert.strictEqual(g.Both.contributions, 20);
  assert.strictEqual(g.Both.bus_factor, 2);            // the same as for the whole portfolio
  assert.strictEqual(g.OnlyB.contributors, 2);
  assert.strictEqual(g.OnlyB.nvidia, 0);
  assert.strictEqual(g.OnlyB.external_companies, 1);   // Acme; carol has no company
  assert.strictEqual(g.OnlyB.no_company, 1);
  assert.deepStrictEqual(R.repos.map(r => r.contributors), [2, 2]);  // single repos are unchanged
  assert.deepStrictEqual(DevStats.compute({ ...data }, rows, win, null).groups, []);  // no groups configured
});

const q = obj => k => (k in obj ? obj[k] : null);

test("the page opens on the last 30 days", () => {
  assert.deepStrictEqual(DevStats.defaultWindow("2025-01-01", "2026-12-04"), { from: "2026-11-05", to: "2026-12-04" });  // 30 days, both ends counted
  assert.deepStrictEqual(DevStats.parseWindow(q({}), "2025-01-01", "2026-12-04"), { from: "2026-11-05", to: "2026-12-04" });
});

test("when the data is shorter than 30 days the default is all of it", () => {
  assert.deepStrictEqual(DevStats.defaultWindow("2026-11-20", "2026-12-04"), { from: "2026-11-20", to: "2026-12-04" });
});

test("last=all, last=24h and explicit dates are read from the query string", () => {
  assert.deepStrictEqual(DevStats.parseWindow(q({ last: "all" }), "2025-01-01", "2026-12-04"), { from: "2025-01-01", to: "2026-12-04" });
  assert.deepStrictEqual(DevStats.parseWindow(q({ last: "24h" }), "2025-01-01", "2026-12-04"), { hours: true });
  assert.deepStrictEqual(DevStats.parseWindow(q({ from: "2025-06-01", to: "2025-06-30" }), "2025-01-01", "2026-12-04"), { from: "2025-06-01", to: "2025-06-30" });
  assert.deepStrictEqual(DevStats.parseWindow(q({ from: "2025-06-01" }), "2025-01-01", "2026-12-04"), { from: "2025-06-01", to: "2026-12-04" });  // one end given: the other is the edge of the data
  assert.deepStrictEqual(DevStats.parseWindow(q({ from: "nonsense", to: "also" }), "2025-01-01", "2026-12-04"), { from: "2026-11-05", to: "2026-12-04" });  // unreadable dates: the default
});

test("a window goes into the URL and comes back the same", () => {
  const first = "2025-01-01", last = "2026-12-04";
  for (const w of [DevStats.defaultWindow(first, last), { from: first, to: last }, { from: "2025-03-01", to: "2025-04-01" }, { hours: true }]) {
    const p = DevStats.windowParams(w, first, last);
    assert.deepStrictEqual(DevStats.parseWindow(k => (k in p ? p[k] : null), first, last), w.hours ? { hours: true } : w);
  }
  assert.deepStrictEqual(DevStats.windowParams(DevStats.defaultWindow(first, last), first, last), {});  // the default needs no parameters
  assert.deepStrictEqual(DevStats.windowParams({ from: first, to: last }, first, last), { last: "all" });
});

test("a window is kept as typed: an early start is not moved, only a late end is cut back", () => {
  const last = "2026-12-04";
  const w = DevStats.parseWindow(k => ({ from: "2020-01-01", to: last })[k] || null, "2025-01-01", last);
  assert.deepStrictEqual(DevStats.checkWindow(w.from, w.to, last), { from: "2020-01-01", to: last });  // a start before any data stays
  assert.deepStrictEqual(DevStats.checkWindow("1999-05-01", "2001-02-03", last), { from: "1999-05-01", to: "2001-02-03" });  // even a window with no data
  assert.strictEqual(DevStats.checkWindow("2025-06-01", "2027-01-01", last).to, last);  // a late end is cut back
  assert.ok(DevStats.checkWindow("2025-06-02", "2025-06-01", last).error);  // reversed
  assert.match(DevStats.checkWindow("2027-01-01", "2027-02-01", last).error, /^The data ends on 2026-12-04/);  // wholly after the last refresh: the capped end would come before the start
  assert.deepStrictEqual(DevStats.checkWindow("2026-12-04", "2027-02-01", last), { from: "2026-12-04", to: last });  // starting on the last day is fine
});

test("pulse.md carries the numbers, the change from the previous period and the definitions", () => {
  const pulse = require("../tools/pulse.js");
  const people = [{ company: "NVIDIA" }, { company: "Acme" }];
  const d = { ...data, generated: "2026-03-31T00:00:00Z", window: { since: "2026-01-01" }, contributors: people,
    activity: { kinds: ["pr"], repos: ["a", "b"], rows: [[0, 0, "2026-03-20", 3], [1, 0, "2026-03-25", 1], [0, 0, "2026-02-25", 1]] } };
  const p = pulse.pulse(d), md = pulse.digest(p);
  assert.ok(md.startsWith("# DSX OS DevStats: summary"));
  for (const h of ["## All time", "## Last 7 days", "## Last 30 days", "## Definitions"]) assert.ok(md.includes(h), h);
  assert.ok(md.includes("Contributions: 5."));                       // all time: 3 + 1 + 1
  assert.ok(md.includes("Contributions: 4; up 300% from 1 in the previous period"));  // last 30 days against the 30 before
  assert.ok(md.includes("NVIDIA 1 (50%), External 1 (50%), Unaffiliated 0 (0%)"));
  assert.ok(!md.includes("undefined") && !md.includes("NaN"));
});

test("pulse.json carries the data's schema_version, or null for data that has none", () => {
  const pulse = require("../tools/pulse.js");
  const d = { ...data, generated: "2026-03-31T00:00:00Z", window: { since: "2026-01-01" }, contributors: [{ company: "NVIDIA" }],
    activity: { kinds: ["pr"], repos: ["a", "b"], rows: [[0, 0, "2026-03-20", 1]] } };
  assert.strictEqual(pulse.pulse({ ...d, schema_version: 1 }).schema_version, 1);
  assert.strictEqual(pulse.pulse(d).schema_version, null);
});

test("the pulse.md definition of a contribution follows the configured kinds", () => {
  const pulse = require("../tools/pulse.js");
  const d = { ...data, generated: "2026-03-31T00:00:00Z", window: { since: "2026-01-01" }, contributors: [{ company: "NVIDIA" }],
    activity: { kinds: ["pr"], repos: ["a", "b"], rows: [[0, 0, "2026-03-20", 1]] } };
  const defn = counted => pulse.digest(pulse.pulse({ ...d, counted })).split("\n").find(l => l.startsWith("- **Contribution:**"));
  assert.ok(defn(["pr"]).startsWith("- **Contribution:** a PR."));                                     // only what is counted
  assert.ok(defn(["commit", "pr", "issue", "pr_comment", "issue_comment"]).includes("a direct commit, a PR, an issue, a PR comment or an issue comment"));
  assert.ok(defn(undefined).includes("or an issue comment"));                                           // older data: all five
  assert.ok(!pulse.digest(pulse.pulse({ ...d, exclude_self_comments: false })).includes("their own PRs"));
  assert.deepStrictEqual(pulse.pulse({ ...d, counted: ["pr"] }).counted, ["pr"]);
});

test("data without `counted` is calculated with all five kinds, and an explicit empty list stays empty", () => {
  const pulse = require("../tools/pulse.js");
  const d = { ...data, generated: "2026-03-31T00:00:00Z", window: { since: "2026-01-01" }, contributors: [{ company: "NVIDIA" }],
    activity: { kinds: ["commit", "pr", "issue", "pr_comment", "issue_comment"], repos: ["a", "b"], rows: [[0, 0, "2026-03-20", 1, 2, 0, 0, 0]] } };
  const legacy = { ...d }; delete legacy.counted;
  const all = pulse.pulse({ ...d, counted: ["commit", "pr", "issue", "pr_comment", "issue_comment"] });
  assert.strictEqual(pulse.pulse(legacy).windows.all.contributions.total, 3);                                  // 1 commit + 2 PRs, not zero
  assert.deepStrictEqual(pulse.pulse(legacy).windows.all.contributions, all.windows.all.contributions);
  assert.strictEqual(pulse.pulse({ ...d, counted: [] }).windows.all.contributions.total, 0);                  // configured empty: stays empty
});

test("the page and pulse read one default for missing `counted`", () => {
  const all = ["commit", "pr", "issue", "pr_comment", "issue_comment"];
  assert.deepStrictEqual(DevStats.countedKinds({}), all);
  assert.deepStrictEqual(DevStats.countedKinds({ counted: ["pr"] }), ["pr"]);
  assert.deepStrictEqual(DevStats.countedKinds({ counted: [] }), []);                                    // configured empty stays empty
  const d = { ...data, generated: "2026-03-31T00:00:00Z", window: { since: "2026-01-01" }, contributors: [{ company: "NVIDIA" }],
    activity: { kinds: all, repos: ["a", "b"], rows: [[0, 0, "2026-03-20", 1, 2, 0, 0, 0]] } };
  const legacy = { ...d }; delete legacy.counted;
  const win = { from: "2026-03-01", to: "2026-03-31" };
  const page = DevStats.kpis(legacy, DevStats.compute(legacy, d.activity.rows, win, null, []), null);        // what the page calls
  assert.strictEqual(page.contributions.total, 3);
  assert.strictEqual(require("../tools/pulse.js").pulse(legacy).windows.last_30_days.contributions.total, 3);  // the same number in pulse.json
});

test("pulse.md says so when no kind of activity is counted", () => {
  const pulse = require("../tools/pulse.js");
  const d = { ...data, generated: "2026-03-31T00:00:00Z", window: { since: "2026-01-01" }, contributors: [{ company: "NVIDIA" }],
    activity: { kinds: ["pr"], repos: ["a", "b"], rows: [[0, 0, "2026-03-20", 1]] } };
  const line = pulse.digest(pulse.pulse({ ...d, counted: [] })).split("\n").find(l => l.startsWith("- **Contribution:**"));
  assert.ok(line.startsWith("- **Contribution:** no kind of activity is counted"));
  assert.ok(line.includes("so the contribution counts above are zero") && !line.includes("every count"));   // not the repo count or other numbers
  assert.ok(!line.startsWith("- **Contribution:** ."));
  assert.ok(pulse.digest(pulse.pulse({ ...d, counted: ["pr"] })).includes("- **Contribution:** a PR."));      // a non-empty list reads as before
});

test("pulse.md opens with the last 30 days, then 7 days, then all time, so a cut-off page keeps the likeliest answer", () => {
  const pulse = require("../tools/pulse.js");
  const d = { ...data, generated: "2026-03-31T00:00:00Z", window: { since: "2026-01-01" }, contributors: [{ company: "NVIDIA" }, { company: "Acme" }],
    activity: { kinds: ["pr"], repos: ["a", "b"], rows: [[0, 0, "2026-03-20", 3], [1, 0, "2026-03-25", 1]] } };
  const md = pulse.digest(pulse.pulse(d)), at = h => md.indexOf(h);
  assert.ok(at("**Last 30 days at a glance:**") > 0 && at("**Last 30 days at a glance:**") < at("## Last 30 days"));
  assert.ok(at("## Last 30 days") < at("## Last 7 days") && at("## Last 7 days") < at("## All time") && at("## All time") < at("## Definitions"));
  assert.ok(/at a glance:\*\* \d[\d,]* PRs merged/.test(md));
  assert.ok(md.indexOf("## Repositories") > md.indexOf("## Definitions") && md.includes("a, b"));          // the repo list comes last, not in the first lines
  assert.ok(!md.includes(";;") && !md.includes("\n\n\n"));                                          // no stray separators or blank lines
  assert.ok(md.includes("`llms.txt` lists every file.\n\n**Last 30 days at a glance:**"));            // a blank line before it
});

test("affiliationLine builds the line to add under login_overrides, quoting what YAML would misread", () => {
  assert.strictEqual(DevStats.affiliationLine("octocat", "Acme", "Mona Lisa"), "octocat: Acme  # Mona Lisa");
  assert.strictEqual(DevStats.affiliationLine("octocat", "Run:ai", "Mona Lisa"), "octocat: Run:ai  # Mona Lisa");   // a colon not followed by a space is fine
  assert.strictEqual(DevStats.affiliationLine("octocat", "Foo: Bar", "M"), 'octocat: "Foo: Bar"  # M');
  assert.strictEqual(DevStats.affiliationLine("octocat", "Foo #1", "M"), 'octocat: "Foo #1"  # M');
  assert.strictEqual(DevStats.affiliationLine("octocat", "no", "M"), 'octocat: "no"  # M');                          // a YAML boolean
  assert.strictEqual(DevStats.affiliationLine("octocat", "2024", "M"), 'octocat: "2024"  # M');                      // a number
  assert.strictEqual(DevStats.affiliationLine("octocat", "3M", "M"), "octocat: 3M  # M");
  assert.strictEqual(DevStats.affiliationLine("octocat", "Acme   Corp", "M"), "octocat: Acme Corp  # M");            // white space is collapsed
});

test("affiliationLine falls back to a placeholder company and the login for the comment", () => {
  assert.strictEqual(DevStats.affiliationLine("octocat", "", ""), "octocat: Company  # octocat");
  assert.strictEqual(DevStats.affiliationLine("octocat", "Acme", "  "), "octocat: Acme  # octocat");
});

test("affiliationLine quotes a login that YAML would not read as text, and escapes quotes in a company", () => {
  assert.strictEqual(DevStats.affiliationLine("0123", "Acme", "M"), '"0123": Acme  # M');          // a number, so the key would not be a string
  assert.strictEqual(DevStats.affiliationLine("no", "Acme", "M"), '"no": Acme  # M');
  assert.strictEqual(DevStats.affiliationLine("octocat", 'Foo: "Bar"', "M"), 'octocat: "Foo: \\"Bar\\""  # M');
});
