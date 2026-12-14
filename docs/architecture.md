# Architecture

Four steps, each reading the output of the one before: Collect, Aggregate, Summarize and Publish. `python3 devstats.py` runs the
first three and serves the page locally. Publish, and the cache that belongs to Collect, only exist in the GitHub Actions run.
The numbered steps are the blue boxes.

```mermaid
flowchart LR
    R["config/repos.yml<br/>which repos"] --> C
    G[("GitHub REST API")] --> C["1. Collect<br/>collector/collect.py"]
    CA[("Actions cache<br/>data/raw between runs")] -- restore --> C
    C --> RAW[("data/raw/*.json<br/>commits, PRs, issues,<br/>comments, profiles")]
    RAW -- save --> CA
    RAW --> A["2. Aggregate<br/>collector/aggregate.py"]
    AF["config/affiliations.yml<br/>config/metrics.yml<br/>who works where, what counts"] --> A
    A --> D[("site/data.json")]
    ST["site/stats.js<br/>the calculation"] --> PU["3. Summarize<br/>tools/pulse.js"]
    D --> PU
    PU --> PJ[("pulse.json, pulse.md<br/>pulse.svg")]
    D --> PUB["4. Publish<br/>upload the site files,<br/>deploy to GitHub Pages<br/>(Actions, daily)"]
    PJ --> PUB
    IDX["site/index.html, site/stats.js<br/>the dashboard page"] --> PUB
    PUB --> V["Dashboard in the browser<br/>recomputes every number<br/>for the chosen window"]
    classDef step fill:#1f6feb,stroke:#0b3d91,color:#ffffff,font-weight:bold
    class C,A,PU,PUB step
```

| Step | Reads | Writes | Notes |
|---|---|---|---|
| 1. Collect | `config/repos.yml`, GitHub API, `GITHUB_TOKEN` | `data/raw/` (git-ignored) | Slow and rate-limited. Comment text is never stored |
| ↳ Cache (Actions only) | `data/raw/` from the previous run | `data/raw/` for the next run | Restored before Collect and saved after it, even when Collect stops part-way, so a repo it finished is not fetched again |
| 2. Aggregate | `data/raw/`, `config/affiliations.yml`, `config/metrics.yml`, `config/repos.yml` (groups), `config/locations.yml` | `site/data.json` | Takes seconds, so affiliation or metric changes re-run offline without re-fetching |
| 3. Summarize | `site/data.json`, `site/stats.js` | `site/pulse.json`, `site/pulse.md`, `site/pulse.svg` | Headline numbers for slides and other sites (see [Pulse](#pulse)). Runs under Node |
| 4. Publish (Actions only) | the files in `site/` | the live GitHub Pages site | Uploads the files as the Pages artifact, then deploys. The page is live when the deploy step succeeds, a few seconds after Collect ends. If the deploy fails the old page stays, the collected data is already in the cache, and a re-run only rebuilds and deploys |

**Then the dashboard**: a static page with no server logic. In the viewer's browser it recomputes every number for the selected date
window from `site/data.json` (daily activity rows by person, repo and day, merged PRs by merge day, and a compact row per PR for PR
handling) and `site/stats.js`. For the exact "last 24 hours" window `data.json` also keeps a timestamp for every event in the last 48
hours (`activity.recent` and `activity.merged_recent`, a few kilobytes); older events keep only their date.

## Pulse

`site/stats.js` holds the dashboard's calculation. The page and `tools/pulse.js` both use it, so the pulse files always agree with
the dashboard. Three files are published next to the dashboard, and `llms.txt` lists them for agents.

**`pulse.json`**

- **Top level:** `windows` (`all`, `last_7_days` and `last_30_days`), `repos`, `generated`, `since`, `schema_version`, `counted` and `exclude_self_comments` (the contribution definition, so `pulse.md` states what is really counted).
- **Each window:** `merged_prs`, `contributions` and `contributors` (each split into NVIDIA, external and unaffiliated, with counts and percentages), `new_contributors`, `bus_factor`, `elephant_factor`, `pr_handling`, `types`, `external_companies`, `tiers`, `top_external_companies` and `previous`.
- **`previous`** has the same numbers for the period of equal length just before the window. It is `null` when there is none. `new_contributors` also carries its own `previous`.
- **Notes:** `new_contributors` does not count the data's first month, which has no history. `pr_handling` is not there when the data has no PR times.

**`schema.md`** (copied from `docs/schema.md`) says what every field in `data.json` and `pulse.json` means, with short recipes for the common agent questions. Both JSON files carry `schema_version`; a test fails when `data.json` gains a field the doc does not name.

**`pulse.md`** has the same numbers as plain Markdown for each window, with the change from the previous period and the definitions, for people and AI agents that cannot run the page. It is written by `digest()` in `tools/pulse.js` from the same data as `pulse.json`.

**`pulse.svg`** is a card for the last 30 days, laid out like the dashboard's Overview and Health. Its "refreshed" time is Pacific, like
the page's top bar. The contributor tiers are in `pulse.json` but not on the card.

`node tools/pulse.js --window all` (or `last_7_days`) draws the card for another window.

## Which repos are tracked

`config/repos.yml` is the only source: one `owner/name` per line, and `#` comments a repo out. Nothing is discovered
from a GitHub org, so a new repo is not counted until it is added. The file lists the DSX OS repos whichever org they live
in, for example `NVIDIA/aicr`. The dashboard header links to it.

The same file has a `groups:` list that puts each repo in one group, the DSX stack layers, in the order they are shown.
The aggregate step stops on a repo that is in two groups, a group that names a repo not in `repos`, or a tracked repo left
out of every group, so a new repo has to be added in both places. The groups go into `data.json`, and the By repository view
rolls each group up (people and companies counted once across its repos).

## What the dashboard shows

A date window card sets the dates for the whole page. Below it are four sections, linked from the bar at the top. A scope line
pinned under the top bar repeats the window and the repository or group, with links to change them. Definitions are in
[metrics](metrics.md) and how companies are assigned is in [affiliation](affiliation.md).

- **Overview**: the headline cards, each linking to its detail.
- **Activity**: contributions over time.
- **Health**: **Summary** (bus factor, elephant factor, momentum) and **PR handling** (how quickly PRs are answered; see [metrics](metrics.md#pr-handling)). Not there when the data has no PR times.
- **Contributions**: one card with the views **By contributor**, **By company**, **By repository** (with each repository's Start and a roll-up per group) and **By country** (see [metrics](metrics.md#countries); not there when the data has no countries).

**Conventions.** People are NVIDIA, External (a company other than NVIDIA was identified) or Unaffiliated (no company identified, so
not counted as external) everywhere on the page. Times are Pacific, and the days in the data are UTC days. Show filters what a table
includes, Display switches between two ways of drawing the same data, and Count chooses which kinds of contribution are counted.
Where an affiliation is missing the page links to GitHub's editor for `config/affiliations.yml`, which forks the repository and
opens a pull request (see [affiliation](affiliation.md#declaring-your-affiliation)).

**Views.** A card with a View choice shows one pane at a time, drawn as tabs.

- The choice is kept in the URL (`?contributions=companies`, `repositories` or `countries`, and `?health=handling`; the first view has
  nothing), beside `from`, `to`, `last`, `repo` and `group`, so a link can open any view of any slice. The top bar's title links to the page
  without parameters, which puts every choice back to its default.
- A link to something inside a view that is not showing, such as `#cocard`, shows that view first, because fragment navigation does not
  reveal hidden content. One helper, `makeViews` in `site/index.html`, does this for every card.
- A new measure is a view in the section it belongs to. A new section needs a reason.

## Incremental collection and the cache rules

Collecting is the slow, rate-limited step, so it avoids refetching what it already has. For each run, in this order:

1. **Recent enough?** If `data/raw/meta.json` says the last run finished, was a full run (no `--max-pages`), covered the
   same repos and `start` date, and is **under 24 hours old**, nothing is fetched at all.
2. **Otherwise, per repo:** a repo that was collected before is updated **incrementally**: only commits, PRs, issues and
   comments that changed since its last run are fetched (starting one hour earlier, to be safe) and merged into the saved
   data by their ids. A repo that is new to the list, or was collected with a different `start` (see `config/repos.yml`), is fetched in full.
3. **Weekly full refresh:** every 7 days a repo is fetched in full anyway, which also drops anything deleted on GitHub.
4. **`--force`** fetches everything in full and ignores the rules above.
5. **Profiles:** cached for 30 days, or 7 days when the profile names no company yet (a person may add one or a public email); entries saved before the email was kept are looked up once more, whatever their age. At most `--max-profiles` (default 300) are looked up per run, most active first;
   the rest wait for the next run. A profile lookup reads only what the person shows on their own profile (company, public email, location, public org memberships): two calls, none for their activity in other repositories. The profile's free-text location is kept in the cache too; a profile saved before it was kept gets one extra call for the location alone (same per-run cap), and is not refetched in full for it.
6. **Rate limit:** the collector waits for the limit to reset (up to `--max-wait-minutes`, default 65) instead of
   failing. Past that it stops and keeps what it finished.

State is kept per repo in `meta.json` (`repo_state`), so a run that stops part-way (for example at the rate limit) keeps the repos it
finished and carries on from there next time. In CI the Actions cache keeps `data/raw` between runs (see the table above), so the
nightly run is incremental too. A first or evicted run is a full fetch.
