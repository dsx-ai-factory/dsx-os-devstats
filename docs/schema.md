# Data schema

The files an AI agent or script reads: `data.json` (everything the dashboard computes from) and `pulse.json` (the headline numbers). `llms.txt` lists them all. This page says what each field means.

Both files carry `schema_version`. It is `1` today. The format may still change without notice until a consumer needs a promise; when a change would break a reader, the version goes up. Times are UTC unless a field says otherwise, and `generated` says when a file was built.

## data.json

| Field | What it holds |
|---|---|
| `schema_version` | The format version of this file |
| `generated`, `window` | When the file was built, and the data window (`since` is the first day with data; `collected_at` is when GitHub was read) |
| `counted` | The kinds of activity that add up to `contributions` (default: `commit`, `pr`, `issue`, `pr_comment`, `issue_comment`) |
| `exclude_self_comments` | True when comments on your own PR or issue are not counted |
| `opted_out` | How many people asked to be left out and have activity in the collected data. Nothing else about them is in the file |
| `totals` | `repos`, `contributors`, `external_contributors`, `companies`, `external_companies`, `coverage` (share of contributors with a known company) and `attribution` (how many people each affiliation signal decided) |
| `contributors` | One row per person, see below |
| `companies` | One row per company, see below |
| `repos` | One row per tracked repo, see below |
| `groups` | The repo groups in display order: `[{name, repos}]` |
| `tiers` | The contributor tiers: `[{name, min, max}]`, by contributions in a window; `max` is null for the last |
| `activity` | Daily activity rows, see below |
| `prs` | One compact row per PR, for PR handling times, see below |
| `monthly` | `{company: {"YYYY-MM": {commits, prs, issues, pr_comments, issue_comments, contributions}}}` |
| `excluded` | Accounts left out of every number: bots, service accounts, deleted accounts. Each has `login`, `kind`, `is_login` (false for a commit author known only by name), its counts and its repos |
| `unmapped_domains` | Email domains seen for people with no company, most common first. A hint for the maintainers, not a contributor list |

### contributors[]

| Field | Meaning |
|---|---|
| `id` | The person's key: the login, or the commit email or name when a commit has no login |
| `login` | GitHub login, or null for a commit author with no linked account |
| `name` | Display name from the GitHub profile or the commits |
| `company` | The company shown for them, or `Unaffiliated / Unknown` |
| `source` | The signal that decided the company: `manual`, `dated`, `email`, `signoff`, `profile_email`, `org` or `profile`, or `unknown`. The rules are in [affiliation.md](https://github.com/dsx-ai-factory/dsx-os-devstats/blob/main/docs/affiliation.md) |
| `external` | True when the company is not NVIDIA and is known |
| `commits`, `prs`, `issues`, `pr_comments`, `issue_comments` | Counts of each kind, over the whole data window. `commits` are direct commits only, not the squash or merge commit of a PR |
| `merged_prs` | Their PRs that were merged |
| `contributions` | The sum of the kinds in `counted` |
| `repos` | Names of the repos they were active in |
| `first`, `last` | First and last activity time |
| `country` | Country from their public profile location, when the data has countries; null if none is known. The location text itself is never stored |
| `history` | Only for people with employers over time: `[{company, from, until}]` |

### companies[]

`company`, `internal` (true for NVIDIA), the counts per kind, `merged_prs`, `contributions`, `people` (how many contributors) and `repos` (how many repos they touched).

### repos[]

`name`, `stars`, `url`, `group`, `start` (the day its history begins), `contributors`, `external_contributors` and `external_companies`.

In a repo row, `external_contributors` counts everyone who is not at NVIDIA, **including people with no identified company**, while `external_companies` counts only identified companies. This differs from `contributors[].external` and `totals.external_contributors`, which are true or counted only for people whose company is known and is not NVIDIA, so an unaffiliated person is `external: false` there. Compare like with like.

### activity

- `kinds`: the order of the five counts in each row.
- `repos`: repo names. A row refers to a repo by its position in this list.
- `rows`: `[contributor index, repo index, "YYYY-MM-DD", commits, prs, issues, pr_comments, issue_comments]`, one row per person, repo and day. The contributor index is the position in `contributors`. The sum over a date range gives any window's numbers; `site/stats.js` does exactly that.
- `merged`: `[contributor index, repo index, "YYYY-MM-DD", count]`, PRs counted on the day they were merged, not opened.
- `recent`: `[contributor index, repo index, "YYYY-MM-DDTHH:MM", kind index]`, one row per event in the last 48 hours. The last item is a position in `kinds` (for example 4 is an `issue_comment`), not a count. Count the rows.
- `merged_recent`: `[contributor index, repo index, "YYYY-MM-DDTHH:MM"]`, one row per PR merged in the last 48 hours. Count the rows.
- Both exist for the exact "last 24 hours" window; older events keep only their date.
- `as_of`: when the data was fetched from GitHub. The dashboard's "last 24 hours" counts back from here. The 7 and 30 day windows in `pulse.json` do not: they end on the UTC day of `generated`, so data fetched on 1 October and aggregated on 3 October ends its windows on 3 October.

### prs

`base` is the earliest PR day. `rows` are `[contributor, repo, minutes after base opened, state, minutes to merge, minutes to first reply, number]`: state is 0 open, 1 merged, 2 closed unmerged, and -1 means none. `open` lists the open PRs as `[repo, number, title, url]`.

## pulse.json

Top level: `schema_version`, `generated`, `as_of`, `since`, `repos`, `counted` (the kinds that count as a contribution, as in `data.json`), `exclude_self_comments` and `windows`. `windows` has three entries: `all`, `last_7_days` and `last_30_days`. Each window ends on the UTC day of `generated`, and `all` starts at `since`.

Every window has these fields. `Split` is an object with `total`, `nvidia`, `external`, `unaffiliated` (counts) and, for each of the three groups, `<group>_pct` (a whole number) and `<group>_label` (text such as `86%`, or `<1%`).

| Field | Type | Meaning |
|---|---|---|
| `from`, `to` | string, `YYYY-MM-DD` | First and last day of the window |
| `repositories` | integer | Repos in the data |
| `types` | object | Counts of `commits`, `prs`, `issues`, `pr_comments`, `issue_comments` in the window (only the kinds in `counted` are non-zero) |
| `merged_prs`, `contributions`, `contributors` | Split | PRs merged in the window, contributions in the window, people with at least one contribution |
| `external_companies` | integer | Companies other than NVIDIA with at least one contributor in the window |
| `bus_factor`, `elephant_factor` | integer | See [metrics.md](https://github.com/dsx-ai-factory/dsx-os-devstats/blob/main/docs/metrics.md) |
| `tiers` | array | One entry per contributor tier: `name`, `min`, `max` (null for the last tier) and a Split of people in it |
| `new_contributors` | object | `total`, `nvidia`, `external`, `unaffiliated` (counts), and `previous`: the count for the period before, or null when the data does not cover it |
| `top_external_companies` | array | Up to 5 entries of `company`, `contributors`, `contributions` |
| `pr_handling` | object | `external` and `nvidia`, each with `opened`, `median_first_reply_minutes` (null when there is no reply) and, for external, `no_response`. **Absent** when the data has no PR times |
| `previous` | object or null | The period of equal length just before the window, with the same fields as above except `new_contributors`, `top_external_companies`, `tiers` and `pr_handling`. It is always null for `all`, and null for the 7 and 30 day windows when the data does not cover a full earlier period |

`pulse.md` has the same numbers as text. More detail is in [architecture.md](https://github.com/dsx-ai-factory/dsx-os-devstats/blob/main/docs/architecture.md#pulse).

## Answering common questions

**How many PRs were merged in the last 30 days?** Read `windows.last_30_days.merged_prs.total` in `pulse.json` (NVIDIA, external and unaffiliated are alongside, and `previous` has the period before).

**Is a GitHub login in the report, and which repos does it contribute to?** Find the row in `contributors` whose `login` matches (GitHub logins are not case sensitive, so compare in lower case). `login` is **null** for a commit author with no linked GitHub account, so a plain `c["login"].lower()` fails on those rows: use `(c["login"] or "").lower()` as below. Its `repos` lists the repos. If there is no such row the login is not in this report: it has no activity in the tracked repos, is a bot, or asked to be left out. For counts per repo, sum the `activity.rows` that carry its position in `contributors`.

```python
import json
d = json.load(open("data.json"))
i, p = next((i, c) for i, c in enumerate(d["contributors"]) if (c["login"] or "").lower() == "octocat")
print(p["company"], p["repos"])
```

**Is a company contributing to these repos?** Take the `contributors` whose `company` matches and read their `repos`. For a count of merged PRs, sum `activity.merged` over those people by repo.

```python
who = {i for i, c in enumerate(d["contributors"]) if c["company"] == "Red Hat"}
repos = d["activity"]["repos"]
print(sorted({repos[r] for p, r, *_ in d["activity"]["rows"] if p in who}))
```

## People in these files

`contributors` lists individual people, with the company shown for each and the signal behind it. It holds more per person than the dashboard's contributors table, which shows name, login, company and its basis, tier, contributions, top repo and last activity: also the counts per kind, the full repo list, first activity, daily activity per repo, a country when the profile names one, and employer history. The dashboard page loads this same file, so anyone who can open the dashboard can read these fields. Comment text and profile text are never stored; only the country is kept from a profile location. Anyone can leave the dashboard: see [Leaving the dashboard](https://github.com/dsx-ai-factory/dsx-os-devstats/blob/main/docs/affiliation.md#leaving-the-dashboard).
