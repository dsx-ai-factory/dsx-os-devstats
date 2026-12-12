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
| `excluded` | Accounts left out of every number: bots, service accounts, deleted accounts. Each has `login`, `kind`, its counts and its repos |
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

### activity

- `kinds`: the order of the five counts in each row.
- `repos`: repo names. A row refers to a repo by its position in this list.
- `rows`: `[contributor index, repo index, "YYYY-MM-DD", commits, prs, issues, pr_comments, issue_comments]`, one row per person, repo and day. The contributor index is the position in `contributors`. The sum over a date range gives any window's numbers; `site/stats.js` does exactly that.
- `merged`: `[contributor index, repo index, "YYYY-MM-DD", count]`, PRs counted on the day they were merged, not opened.
- `recent`, `merged_recent`: the same for the last 48 hours, with a time of day, for the exact "last 24 hours" window.
- `as_of`: when the data was fetched; "last 30 days" counts back from here.

### prs

`base` is the earliest PR day. `rows` are `[contributor, repo, minutes after base opened, state, minutes to merge, minutes to first reply, number]`: state is 0 open, 1 merged, 2 closed unmerged, and -1 means none. `open` lists the open PRs as `[repo, number, title, url]`.

## pulse.json

Top level: `schema_version`, `generated`, `as_of`, `since`, `repos`, `counted` (the kinds that count as a contribution, as in `data.json`), `exclude_self_comments` and `windows`. `windows` has `all`, `last_7_days` and `last_30_days`, each with a `previous` period of the same length. A window holds `merged_prs`, `contributions` and `contributors` (split into NVIDIA, external and unaffiliated, with counts and percentages), `new_contributors`, `bus_factor`, `elephant_factor`, `pr_handling`, `types`, `external_companies`, `tiers` and `top_external_companies`. Details are in [architecture.md](https://github.com/dsx-ai-factory/dsx-os-devstats/blob/main/docs/architecture.md#pulse). `pulse.md` has the same numbers as text.

## Answering common questions

**How many PRs were merged in the last 30 days?** Read `windows.last_30_days.merged_prs.total` in `pulse.json` (NVIDIA, external and unaffiliated are alongside, and `previous` has the period before).

**Is a GitHub login in the report, and which repos does it contribute to?** Find the row in `contributors` whose `login` matches (GitHub logins are not case sensitive, so compare in lower case). Its `repos` lists the repos. If there is no such row the login is not in this report: it has no activity in the tracked repos, is a bot, or asked to be left out. For counts per repo, sum the `activity.rows` that carry its position in `contributors`.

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

`contributors` lists individual people, with the company shown for each and the signal behind it. It holds the same fields as the dashboard's contributors table and nothing more. Comment text and profile text are never stored. Anyone can leave the dashboard: see [Leaving the dashboard](https://github.com/dsx-ai-factory/dsx-os-devstats/blob/main/docs/affiliation.md#leaving-the-dashboard).
