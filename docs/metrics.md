# What counts as a contribution

A **contribution** is any one of the following, attributed to the person who did it. Every individual item counts separately: three comments
on one pull request, or one comment on each of three pull requests, are three contributions. Each is dated when it
happened (its creation date).

| Type | Counts when | Config key |
|---|---|---|
| Direct commit | A commit that is not part of a PR: not the squash or merge commit GitHub writes for a PR, and not a merge commit | `commit` |
| Pull request opened | The person opens a PR, in any state (open, closed or merged) | `pr` |
| Issue opened | The person opens an issue (PRs are not counted as issues) | `issue` |
| Comment on a pull request | A conversation comment or an inline review comment on a PR | `pr_comment` |
| Comment on an issue | A comment on an issue | `issue_comment` |

**Contributions = direct commits + PRs opened + issues opened + PR comments + issue comments**, excluding comments on your own PR or issue.

## Time window

The dashboard shows contributions for a **selectable window**. It opens on the **last 30 days**, the same window as the summary card; choose a preset (last 24 hours,
last 7, 30 or 90 days, last 6 or 12 months) or set a start and end date. Every card, table, the heatmap and the
trend chart are recalculated for the window, and an activity counts only if its date falls inside it, start and end dates included.

The window is stored in the URL so a view can be shared: no parameters is the last 30 days (or all the data when it is shorter),
`?last=all` is all the collected data, `?last=24h` is the last 24 hours, and `?from=YYYY-MM-DD&to=YYYY-MM-DD` is any dates. A link with no parameters used to open on all the data (and, briefly, on the last 90 days); it now opens on the last 30 days. There is no "All time" button: pick a start date before the data to see everything.

A start date can be any day in the past, and the window is exactly the dates you choose: nothing is moved or cut. Each
repository's data begins on its own day (its oldest commit, or the day it was created if that is earlier; shown as **Start** under
By repository, and limited only if `config/repos.yml` sets a `start`). Days before that count as no activity, so when the window
begins before some repositories have data, one line under the dates says so ("Only 2 of 3 repositories have data this far back",
or "No data before 2019-02-26"). Comparisons with the window before it are left out when that window would begin before the data.
The latest date is the date of the last data refresh. "Contributors" means people with any activity in the window, including commits.
Company attribution does not depend on the window.

## Not counted

- **Commits that belong to a PR.** A squash-merged PR produces one commit and one PR, so counting both would count the
  same work twice. A commit is treated as the PR's own when its title ends in `(#123)` or starts with
  `Merge pull request #`, when it is the commit GitHub recorded for a merged PR (`merge_commit_sha`), or when it is a
  merge commit. Everything else is a direct commit and counts. Rebase-merged PRs leave each of their commits looking
  direct except the last, so such repos count a little more. Data collected before these flags existed counts no
  commits until the repo is collected again (a weekly full refresh, or `--force`).
- **Comments on your own PR or issue.** Replying to reviewers on your own work is not engagement with someone else's.
  In the first full run about a third of human PR comments were of this kind, and individual PRs had 100+ comments.
  Set `exclude_self_comments` to `false` to count them.
- **Review approvals** that carry no comment, edits to comments, reactions, and stars.
- **Bots, service accounts and deleted accounts** (`dependabot`, `renovate`, `[bot]` accounts, CI accounts and project robots such as `circleci-runai` and `k8s-ci-robot`, and `ghost`, GitHub's placeholder for deleted users). They are listed under "Excluded accounts" at the bottom of the dashboard with all-time counts, so it is visible what was left out. Lists are in `config/affiliations.yml` (`bots`, `service_accounts`, `deleted_accounts`).
- Comment text is never stored, only who commented, where and when.

## Merged PRs

The headline number. A **merged PR** is counted on the day it was merged, for its author, so it follows the date
window and repo filter like everything else. It is a subset of the PRs opened, not an extra contribution, and it is the
measure least affected by volume (a comment or a typo fix is not a merged PR).

## External share

The Overview cards for contributions, merged PRs and contributors each carry a bar split the same way, so the three can be compared: **NVIDIA**,
**External** (a company other than NVIDIA was identified) and **Unaffiliated** (no company was found, so they are not
counted as external). Many external contributors with few merged PRs shows up as a high share of contributors but a low
share of merged PRs.

## Companies table

One row per company, for the selected window and repository (or group of repositories), ranked by contributions. Include NVIDIA adds NVIDIA to the list.

- **Contributors:** the people at that company who were active in the window.
- **Repositories:** how many repositories those people contributed to, and the three where the company has the most contributions; the full list, in the same order, is in the tooltip. The column is on by default; clearing Show repositories hides it. Expanding a company lists its people and, with the column on, the repositories each one worked in with their contributions there.
- **Contributions:** the company's total, as a bar split into the kinds of contribution that count (see "What counts as a contribution").
- **Unaffiliated:** people with no company identified are one row, last in the list, not a company.

## Contributor tiers

People are grouped by their contributions in the selected window: **Drive-by** (1 to 2), **Regular** (3 to 10) and
**Core** (11 or more). People with activity but no counted contribution are shown as a separate
**No counted contribution** row (it appears only when someone is in it), so the rows always add up to all contributors. The cut-offs are in `config/metrics.yml`; they are
thresholds, not weights. Clicking a tier in the Contributions card (By contributor) limits the contributor table to it; the tier bars always follow the window and repository, not the table's search or the NVIDIA / External / Unaffiliated filter.

## Health

All of these follow the selected window and repository (or group of repositories), and use the contributions defined above.

- **Bus factor**: the smallest number of people who together account for at least half of all contributions. The Who list names them with their shares and repositories.
- **Elephant factor**: the same count for companies. NVIDIA counts as a company; "unaffiliated" is not one company, so those people are left out and the percentages are of what identified companies contributed. It is 0 when no company has any contributions.
- **Active contributors**: people with at least one counted contribution in the window. The card compares it with the window of the same length before it; the comparison is left out for the full range, for the last 24 hours, and when the earlier window would start before the data.
- **New contributors**: people whose first counted contribution in all the data falls inside the window, whichever repository it was in. The card splits them into NVIDIA, external and unaffiliated, compares with the window of the same length before it (left out when that would start before the data), and its Who list gives each person's first day, first repository and contributions in the window. The month the data starts has no history, so nobody is new in it. With a repository selected, only newcomers who contributed to it in the window are listed. For the last 24 hours the days it touches are used. For the full range the number is the active contributors minus anyone whose first counted contribution is in the first month of the data.
- **Active contributors view** (Activity): people with a counted contribution in each month, split by who they are or by new and returning. Months with nobody are listed as zero.
  - **New**: the person's first month with a counted contribution in the data, whatever the window, repository or From filter.
  - **Returning**: any later month.
  - The first month of the data has no history, so nobody is new in it.
  - **Retention**: the share of people active in the month before who were active again, for the latest complete month. It uses both whole months, not just the days in the window.
  - **From** limits the view to NVIDIA, external companies or unaffiliated people. Retention follows it.

## PR handling

The PR handling view of Health. It follows the selected repository (or group of repositories). The Overview card "typical first reply, External PRs" shows two figures from it for the same window: the External typical time to first reply (with NVIDIA's beside it) and the External share with no response. It has two parts.

**PRs opened in the window**, by who opened them (NVIDIA, external, unaffiliated, and all together), in three groups. When "the last 24 hours" is selected the view uses the date range chosen before it (all dates if none), since a day is too short to measure how long PRs take, and says so. Every row is about the PRs opened in the window, as they stand now, and counts show their share of the PRs opened.

*Volume*
- **PRs opened:** the denominator for everything else.
- **PRs merged**, **Closed without a merge** and **Still open:** where those PRs stand now. They add up to the PRs opened, and each has its share of them. Recent PRs have had less time, so the share still open is higher in a recent window.

*Responsiveness*
- **Typical time to first reply** (TTFR, called time to first response elsewhere): the median, the middle PR (half were answered faster, half slower), among the PRs that got a **reply**. A reply is the first comment on the PR from someone other than its author, not counting bots and the accounts under "Excluded accounts". A bare approval or a merge with no comment leaves no comment, so neither is a reply. A "was" figure beside it is the same for the window of the same length before, when the data reaches back that far.
- **9 in 10 first replies come within:** the 90th percentile: of the PRs that got a reply, 9 in 10 got it within this time, and the slowest 1 in 10 waited longer. It is about replies, not about all PRs: a PR with no reply is not in it, so the share of all PRs replied to within this time is lower (see the next two rows). The median hides the PRs that wait a long time, and those are the ones people remember. Clicking it lists those slowest PRs, the ones past the mark. It is shown only for 20 or more PRs, since with fewer the top tenth is one or two PRs. There is no 99th percentile for the same reason.
- **No response:** the PRs that got no reply and are not merged: closed without a merge, or still open. It is the one figure that counts the silent PRs, which the timing rows cannot show, and it is the two rows below added together. A merged PR with no comment is not counted: a merge is a response, and internal PRs are often merged without a comment, so counting them would make NVIDIA look worse than it is.
  - **Closed unmerged, no reply:** closed without a merge, and nobody but the author commented. Read it with care: it is often the author closing their own PR (superseded, withdrawn or a draft), and who closed a PR is not recorded yet, so on its own it cannot tell a serious problem from none.
  - **Open with no reply yet:** opened in the window, still open, and no reply. The note beside the count is how long the longest has waited. The PRs still open from any date are in "Open PRs now".

*Throughput*
- **Typical time to merge** and **9 in 10 merged PRs were merged within:** from opening to the merge, among merged PRs: the median and the 90th percentile, with the same 20-PR rule and "was" figure.

The two rows of each timing pair (the typical and the 9-in-10 time to first reply, and the same for merging) share one unit across all their columns, so they compare at a glance: minutes if all are under an hour, hours up to about 16 days, otherwise days. A column with fewer than 20 PRs (usually Unaffiliated) is shown muted, with a footnote under the table saying how many PRs it has.

A **dash** means there is nothing to show, and the hover says why (no PRs in the group, or fewer than 20 to judge a 9-in-10 time by). A real zero shows as **0**.

**Click a number** to list the PRs behind it, under the tables: the PR (linked; the title is known only for PRs still open, the others show as `#123`), repository, author, company, when it was opened, its status, the time to the first reply and to the merge or how long it has been open. A list shows 50 rows and a "Show more" button, can be sorted by Opened, First reply or the last column, and has the same count as the number you clicked. The slowest-tenth lists start with the slowest PR.

**Open PRs now:** the PRs still open when the data was fetched (not limited to the window), by how long they have been open (under 7 days, 7 to 30, 30 to 90, over 90) and by who opened them, with the oldest open external PRs listed (title, repository, author, age, and whether anyone has replied). Two rows under the age bands give the **typical age** (the middle open PR) and the **oldest** open PR, for each kind of author and for all of them; click an oldest figure to list every open PR of that kind, the longest open first (the first row is the oldest, and the list has as many rows as the kind has open PRs). The average is left out: a few PRs stuck for a year would drag it up and say little about the rest. The Overview's External PRs card carries the same numbers for External PRs: how many are open, their typical age and the oldest.

PRs closed without a merge count as opened, not as merged. Time to close is not here: it needs the close time of PRs and issues, which is not stored. Times come from when the data was collected, so a comment added later shows up after the next run.

## Countries

Contributors per country, for the people active in the selected window and repository (or group of repositories), each split into NVIDIA, other companies and no company identified.

- **Source:** the free-text location on the person's GitHub profile, turned into a country by `config/locations.yml` (country names, common spellings and cities, and US states). Nothing is sent to an outside service.
- **Table or map:** the table lists every country and has a search box for the name. The map shades each country by contributors or by contributions on a log scale, so a few large countries do not wash out the rest; hover for the numbers. Six very small countries (Singapore, Hong Kong, Macau, Malta, Bahrain, Mauritius) are dots. Unknown is not on the map; the line under it gives its count. The outlines are in `site/world.json`, built by `tools/build_world.py` from Natural Earth (public domain) through world-atlas (ISC; see [NOTICES](../NOTICES)).
- **Unknown:** a person with no location, or one that names no country we know ("Remote", "Earth"), is counted as Unknown. The card says for how many contributors a country is known. Fix a wrong or missing match by adding the spelling or city to the config.
- **Privacy:** only the country is kept. The location text stays in the collector's cache and never reaches `site/data.json`; the page shows counts per country and never a person's country.
- **Coverage:** it is only as good as the profiles. Many people leave the field empty, and a location can be out of date or a joke.

## Known caveats

- Every other comment counts, including each inline review comment, so heavy reviewers score high and one long thread
  adds up. Contributions measure activity, not impact. If that skews rankings, options are counting distinct threads
  engaged instead of raw comments, or weighting types differently.
- A contribution is dated by its creation time, not by when it was last edited.

## Changing the definition

`config/metrics.yml` lists which types are counted:

```yaml
counted: [commit, pr, issue, pr_comment, issue_comment]
exclude_self_comments: true
tiers:
  - {name: Drive-by, max: 2}
  - {name: Regular, max: 10}
  - {name: Core}
```

Add `commit` to include commits, or remove a type to exclude it. Valid types are `commit`, `pr`, `issue`,
`pr_comment`, `issue_comment`; anything else is rejected. Re-run `python3 devstats.py --no-collect` to re-aggregate
from the cached data. The dashboard's definition panel reads the list from the data, so it always matches.

## Contributor types

- **NVIDIA:** company is listed in `internal_companies`.
- **External company:** any other company that could be identified.
- **Unaffiliated:** no company signal was found for the person. They are a separate bucket and are **not** counted
  as external, because some may be NVIDIA employees using private emails.
  Each person's "Basis" shows how their company was determined; see [affiliation](affiliation.md).

### Last 24 hours

Everything else is counted by calendar day (UTC). "Last 24 hours" is exact: it covers the 24 hours before the data was
refreshed (`activity.as_of` in `data.json`), down to the minute. To support it, the aggregator keeps a timestamp for every
event in the last 48 hours (`activity.recent` and `activity.merged_recent`, a few kilobytes); older events keep only their date. The window's start and end are shown in Pacific time, like the
top bar; the dates of every other window are UTC days. The preset is stored
in the URL as `?last=24h`. The window is relative to the refresh time, not to when you open the page.
