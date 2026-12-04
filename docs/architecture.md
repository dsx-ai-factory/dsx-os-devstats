# Architecture

Three steps, each reading the output of the one before. `python3 devstats.py` runs all of them. A small fourth step, Pulse,
summarises the result. In the diagram below the four numbered steps are the blue boxes. The cache, the upload and the deploy are
not part of the pipeline: they only exist in the GitHub Actions run that publishes the site.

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
    D --> S["3. Dashboard<br/>site/index.html"]
    ST["site/stats.js<br/>the calculation"] --> S
    ST --> PU["4. Pulse<br/>tools/pulse.js"]
    D --> PU
    PU --> PJ[("pulse.json<br/>pulse.svg")]
    S --> UP["Upload artifact<br/>the site files"]
    PJ --> UP
    UP --> P["Deploy to GitHub Pages<br/>(Actions, daily)"]
    classDef step fill:#1f6feb,stroke:#0b3d91,color:#ffffff,font-weight:bold
    class C,A,S,PU step
```

| Step | Reads | Writes | Notes |
|---|---|---|---|
| Collect | `config/repos.yml`, GitHub API, `GITHUB_TOKEN` | `data/raw/` (git-ignored) | Slow and rate-limited. Comment text is never stored |
| Aggregate | `data/raw/`, `config/affiliations.yml`, `config/metrics.yml`, `config/repos.yml` (groups), `config/locations.yml` | `site/data.json` | Takes seconds, so affiliation or metric changes re-run offline without re-fetching |
| Dashboard (in the browser, after the deploy) | `site/data.json`, `site/stats.js` | nothing | Static page, no server logic. Recomputes every number in the browser for the selected date window |
| Pulse | `site/data.json`, `site/stats.js` | `site/pulse.json`, `site/pulse.svg` | Headline numbers for slides and other sites. Runs under Node |
| Cache (Actions only, around Collect) | `data/raw/` from the previous run | `data/raw/` for the next run | Restored before Collect and saved after it, even when Collect stops part-way, so a repo it finished is not fetched again |
| Upload and deploy (Actions only, last) | the files in `site/` | the live GitHub Pages site | The page is live when the deploy step succeeds, a few seconds after Collect ends. If the deploy fails the old page stays, the collected data is already in the cache, and a re-run only rebuilds and deploys |

Python 3.11+ with one dependency, PyYAML, for the config files. `data.json` carries daily activity rows (person, repo, day,
counts per type) and merged PRs by merge day (`activity.merged`), which is what lets the page recompute for any date window.
It also carries a compact row per PR (`prs`: author, repo, when it was opened, its state, and the minutes to the first reply and to the merge), about 36 bytes each, which is what the PR handling view is computed from; titles are kept only for PRs still open.

## Pulse

`site/stats.js` holds the dashboard's calculation. The page and `tools/pulse.js` both use it, so the pulse files always
agree with the dashboard. Two files are published next to the dashboard.

**`pulse.json`**

- Top level: `windows`, `repos`, `generated` and `since`.
- `windows` has `all`, `last_7_days` and `last_30_days`.
- Each window has:
  - `merged_prs`
  - `contributions` and `contributors`, each split into NVIDIA, external and unaffiliated, with counts and percentages
  - `new_contributors`: people whose first contribution falls in the window (not counting the data's first month, which has no history), split NVIDIA / external / unaffiliated, with `previous`, the count for the window before it (`null` when there is none)
  - `bus_factor` and `elephant_factor`
  - `pr_handling`: the typical (median) minutes to first reply and the PRs opened for External and for NVIDIA, and the External PRs with no response (closed unmerged or still open with no reply); not there when the data has no PR times
  - `types`, `external_companies`, `tiers` and `top_external_companies`
  - `previous`, the same numbers for the period of equal length just before it (`null` for the full collected range)

**`pulse.svg`** is a card for the last 30 days, laid out like the dashboard's Overview and Health. It shows the repos, then
contributions, merged PRs, the typical first reply to External PRs (with NVIDIA beside it and the share of External PRs with
no response, as on the page), contributors, new contributors and external companies (each count with its NVIDIA / external /
unaffiliated split and a trend against the previous period), a one-line health strip with the bus and elephant factors,
and the top five external companies. The "refreshed" time at the top is in Pacific time, like the page's top bar. The
contributor tiers are in `pulse.json` but not on the card. The footer links to this repo.

`node tools/pulse.js --window all` (or `last_7_days`) draws the card for another window.

## Which repos are tracked

`config/repos.yml` is the only source: one `owner/name` per line, and `#` comments a repo out. Nothing is discovered
from a GitHub org, so a new repo is not counted until it is added. The file lists the DSX OS repos whichever org they live
in, for example `NVIDIA/aicr`. The dashboard header links to it.

The same file has a `groups:` list that puts each repo in one group, the DSX stack layers, in the order they are shown.
The aggregate step stops on a repo that is in two groups, a group that names a repo not in `repos`, or a tracked repo left
out of every group, so a new repo has to be added in both places. The groups go into `data.json`; the By repository view
rolls each group up (people and companies counted once across its repos), and picking a group, like picking a repo, limits
the whole page to it and is kept in the URL as `?group=`.

## What the dashboard shows

A date window card sets the dates for the whole page. Below it are four sections, linked from the bar at the top, in this order.

**Date window card**

- Names the window and gives its dates once.
- Preset buttons, with the start and end date inputs beside them.
- A repository or group line, only when one is picked.

**Scope line**, pinned under the top bar so it stays in view while you scroll

- Repeats the scope, for example "Showing the last 30 days · all 58 repositories".
- "change" beside the dates goes to the window card. "change" beside the repositories opens By repository to pick a group or a repository. "show all" appears when one is picked.

**Sections**

- **Overview**: the headline cards.
  - Contributions, merged PRs and contributors each carry an NVIDIA / external / unaffiliated bar.
  - The External PRs card shows the typical first reply and the share with no response (both follow the window), then how many are open, their typical age and the oldest (open PRs do not follow the window). With a window of hours there is no first reply, so the card leads with the age. It is not there when the data has no PR times.
  - Each card ends in a link to the detail: Activity, PR handling, by contributor, by company or by repository. A link into a view that is not showing opens it.
- **Activity**: running total, per month, or active contributors split into new and returning, with a From filter.
- **Health**: a View choice. It is not there when the data has no PR times.
  - **Summary**: bus factor, elephant factor, active-contributor momentum, new contributors and how concentrated the work is.
  - **PR handling**: how quickly PRs are answered and which are still open, by who opened them. Any number can be clicked to list its PRs (see [metrics](metrics.md#pr-handling)).
- **Contributions**: one card with a View choice, each view showing a headline count.
  - **By contributor**: the contributor tiers on top (click one to limit the table to it), and a filterable table with a Tier column and the basis for each affiliation. A collapsed list of excluded accounts (bots, service accounts) sits under it; its totals are all-time and do not follow the window.
  - **By company**: a table (click a company to list its contributors) or a company-by-month heatmap, under its own Show choice. Include NVIDIA applies to both. The table has a Repositories column: how many repositories the company contributes to and the three with the most contributions, all of them on hover. It is on by default, and clearing Show repositories hides it. With it on, an expanded company also lists each person's repositories.
  - **By repository**: contributors per repository, with its Start (the day its collected history begins), bus factor and elephant factor, and a roll-up per group (see "Which repos are tracked"). A search box narrows the table by repository or group name. Clicking a repository or a group filters the whole page to it, and the page stays on this view.
  - **By country**: contributors per country, as a table or a world map, from the location on their GitHub profile (see [metrics](metrics.md#countries)). Counts only. The view is not there when the data has no countries.

**Affiliation changes.** The page links to GitHub's editor for `config/affiliations.yml` (see [affiliation](affiliation.md#declaring-affiliations)) from:

- the By contributor count line
- an "add" link beside each unaffiliated person
- the line under the By company table
- an "Add people to <company>" row in an expanded company
- the Overview note and the definition

The editor forks the repository and opens a pull request. It cannot be prefilled.

**Conventions**

- **Groups of people**: **NVIDIA**, **External** (a company other than NVIDIA was identified) and **Unaffiliated** (no company identified, so not counted as external), in every legend, table and tooltip.
- **Numbers** in tables have thousands separators.
- **Times** are Pacific time (the nightly run is at midnight Pacific): when the data was collected in the top bar, the "as of" time of the open PRs, and the labels of the last-24-hours window. The UTC time is in the top bar's tooltip.
- **Days** in the data are UTC days, so the dates in the windows are dates, not times. A hover on the window title says so.
- **Show** is for filters (which kinds of people or contribution a table includes). **Display** switches between two ways of drawing the same data (Table | Map, Table | By month). **Count** is for which kinds of contribution a chart or a table counts.
- A label with a definition on hover has a dotted underline.
- The **?** beside a section title opens a short note: one sentence on what the section shows, then the terms it uses. The "contributions" links show the full definition. Click the ? again, click elsewhere or press Escape to close it.

**Views**

- A card with a View choice shows one pane at a time. It is drawn as tabs; the radio buttons underneath carry the state and the keyboard.
- The choice is kept in the URL: `?contributions=companies`, `repositories` or `countries`, and `?health=handling`. The first view has nothing in the URL.
- These sit beside the window and repository parameters (`from`, `to`, `last`, `repo`, `group`), so a link can open any view of any slice.
- A link to something inside a view that is not showing, such as `#cocard` or `#conc`, shows that view first, because fragment navigation does not reveal hidden content. One helper, `makeViews` in `site/index.html`, does this for every card.
- A new measure is a view in the section it belongs to. A new section needs a reason.
- The title in the top bar links to the page without parameters or a fragment, so clicking it puts every choice (dates, repository, views, searches) back to its default.

Definitions are in [metrics](metrics.md) and how
companies are assigned is in [affiliation](affiliation.md).

"External" means a company not listed in `internal_companies`. People with no identified company are shown as
"Unaffiliated", separate from named companies.

## Incremental collection and the cache rules

Collecting is the slow, rate-limited step, so it avoids refetching what it already has. For each run, in this order:

1. **Recent enough?** If `data/raw/meta.json` says the last run finished, was a full run (no `--max-pages`), covered the
   same repos and `start` date, and is **under 24 hours old**, nothing is fetched at all.
2. **Otherwise, per repo:** a repo that was collected before is updated **incrementally**: only commits, PRs, issues and
   comments that changed since its last run are fetched (starting one hour earlier, to be safe) and merged into the saved
   data by their ids. A repo that is new to the list, or was collected with a different `start` (the optional limit in `config/repos.yml`, or the repo's own `start` when it has one, as in `- {repo: owner/name, start: 2019-02-26}`; with neither, a repo starts at its own beginning, worked out once and kept in its state), is fetched in full. A repo's own `start` is read per repo, so changing it refetches only that repo.
3. **Weekly full refresh:** every 7 days a repo is fetched in full anyway, which also drops anything deleted on GitHub.
4. **`--force`** fetches everything in full and ignores the rules above.
5. **Profiles:** cached for 30 days, or 7 days when the profile names no company yet (a person may add one or a public email); entries saved before the email was kept are looked up once more, whatever their age. At most `--max-profiles` (default 300) are looked up per run, most active first;
   the rest wait for the next run. The profile's free-text location is kept in the cache too; a profile saved before it was kept gets one extra call for the location alone (same per-run cap), and is not refetched in full for it.
6. **Rate limit:** the collector waits for the limit to reset (up to `--max-wait-minutes`, default 65) instead of
   failing. Past that it stops and keeps what it finished.

State is kept per repo in `meta.json` (`repo_state`), so a run that stops part-way (for example at the rate limit) keeps
the repos it finished and carries on from there next time. In CI, `data/raw` is kept between runs with the Actions cache,
so the nightly run is incremental too. The cache is saved even if collecting fails part-way. A first or evicted run is a
full fetch.
