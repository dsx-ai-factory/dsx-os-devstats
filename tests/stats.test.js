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
