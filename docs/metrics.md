# What counts as a contribution

A **contribution** is any one of the following, attributed to the person who did it. Every individual item counts separately: three comments
on one pull request, or one comment on each of three pull requests, are three contributions. Each is dated when it
happened (its creation date).

| Type | Counts when | Config key |
|---|---|---|
| Pull request opened | The person opens a PR, in any state (open, closed or merged) | `pr` |
| Issue opened | The person opens an issue (PRs are not counted as issues) | `issue` |
| Comment on a pull request | A conversation comment or an inline review comment on a PR | `pr_comment` |
| Comment on an issue | A comment on an issue | `issue_comment` |

**Contributions = PRs opened + issues opened + PR comments + issue comments**, excluding comments on your own PR or issue.

## Time window

The dashboard shows contributions for a **selectable window**: choose a preset (all time, last 24 hours, last 7, 30 or 90
days, last 12 months) or set a start and end date. Every card, table, the heatmap and the trend chart are recalculated for the window,
and an activity counts only if its date falls inside it, start and end dates included. The window is stored in the URL
(`?from=YYYY-MM-DD&to=YYYY-MM-DD`) so a view can be shared.

The earliest selectable date is the collector's `--since` date (default 2025-01-01), shown on the page; the latest is
the date of the last data refresh. "Contributors" means people with any activity in the window, including commits.
Company attribution does not depend on the window.

## Not counted

- **Commits.** They are collected and shown as a reference column, but are not part of contributions. A squash-merged PR
  produces one commit and one PR, so counting both would count the same work twice. A person who only pushes directly
  to the default branch therefore shows 0 contributions; the commit count still shows their activity.
- **Comments on your own PR or issue.** Replying to reviewers on your own work is not engagement with someone else's.
  In the first full run about a third of human PR comments were of this kind, and individual PRs had 100+ comments.
  Set `exclude_self_comments` to `false` to count them.
- **Review approvals** that carry no comment, edits to comments, reactions, and stars.
- **Bots, service accounts and deleted accounts** (`dependabot`, `renovate`, `[bot]` accounts, CI accounts such as `circleci-runai`, and `ghost`, GitHub's placeholder for deleted users). They are listed under "Excluded accounts" at the bottom of the dashboard with all-time counts, so it is visible what was left out. Lists are in `config/affiliations.yml` (`bots`, `service_accounts`, `deleted_accounts`).
- Comment text is never stored, only who commented, where and when.

## Merged PRs

The headline number. A **merged PR** is counted on the day it was merged, for its author, so it follows the date
window and repo filter like everything else. It is a subset of the PRs opened, not an extra contribution, and it is the
measure least affected by volume (a comment or a typo fix is not a merged PR).

## External share, three ways

The dashboard splits merged PRs, contributions and contributors the same way, so the three can be compared: **NVIDIA**,
**External** (a company other than NVIDIA was identified) and **Unaffiliated** (no company was found, so they are not
counted as external). Many external contributors with few merged PRs shows up as a high share of contributors but a low
share of merged PRs.

## Contributor tiers

People are grouped by their contributions in the selected window: **Drive-by** (1 to 2), **Regular** (3 to 10) and
**Core** (11 or more). People whose only activity is commits have no counted contribution and are shown as a separate
**Commits only** row, so the rows always add up to all contributors. The cut-offs are in `config/metrics.yml`; they are
thresholds, not weights.

## Known caveats

- Every other comment counts, including each inline review comment, so heavy reviewers score high and one long thread
  adds up. Contributions measure activity, not impact. If that skews rankings, options are counting distinct threads
  engaged instead of raw comments, or weighting types differently.
- A contribution is dated by its creation time, not by when it was last edited.

## Changing the definition

`config/metrics.yml` lists which types are counted:

```yaml
counted: [pr, issue, pr_comment, issue_comment]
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
event in the last 48 hours (`activity.recent` and `activity.merged_recent`, a few kilobytes); older events keep only their date. The preset is stored
in the URL as `?last=24h`. The window is relative to the refresh time, not to when you open the page.
