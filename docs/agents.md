# Using the dashboard data with an AI agent

The dashboard page is built by JavaScript, so an agent that fetches it sees no numbers. The same data is published as static files next to the page. This page says what an agent can do with them today and what is planned. Field meanings are in [schema.md](schema.md).

The agent work has three steps, named **Read**, **Look up** and **Ask** (tracked in [#112](https://github.com/dsx-ai-factory/dsx-os-devstats/issues/112)). They are separate from the phases in the [roadmap](roadmap.md).

## What works today: Read

| Step | File | What for |
|---|---|---|
| 1 | `llms.txt` | The index: every published file and what it is for. Start here |
| 2 | `schema.md` | What each field in the data files means, with recipes |
| 3 | `pulse.md` or `pulse.json` | The headline numbers for all time, the last 7 days and the last 30 days, with the change from the previous period |
| 4 | `data.json` | Everything the dashboard computes from: every contributor, company, repo and daily activity row |

All of them are static and refreshed every night. `generated` in the JSON files says when, and `schema_version` says which format.

### Questions an agent can answer

**From `pulse.md` or `pulse.json` alone**

| Question | Where |
|---|---|
| How many PRs were merged in the last 7 or 30 days, or all time? Contributions and contributors? | `windows.<window>.merged_prs`, `contributions`, `contributors` |
| How many new contributors? What are the bus factor and elephant factor? | `new_contributors`, `bus_factor`, `elephant_factor` |
| Which external companies contributed most? How many companies other than NVIDIA? | `top_external_companies`, `external_companies` |
| How fast do external PRs get a first reply, and how many get none? | `pr_handling` |

**From `data.json`** (needs code; [schema.md](schema.md) has a recipe for the first three)

| Question | Where |
|---|---|
| Is `<github id>` in the report, and which repos does it contribute to? | the person's row in `contributors` (compare logins in lower case); `repos` lists them. No row means not in this report |
| Is `<company>` contributing to these repos? | the `contributors` of that company, and their `repos`; `activity.merged` gives their merged PRs per repo |
| Which repos have the most contributors, or external contributors? | `repos` |
| Which countries have the most contributors, and for how many is the country known? | `country` in `contributors` |
| Which repo groups exist, and which repos are in one? | `groups` |
| How many accounts are left out as bots or service accounts? | `excluded` |

**Not in the data.** An agent should say so, not look elsewhere for it: comment text, email addresses, and who asked to be left out. `opted_out` is a count only, and a missing login could be an opt-out, a bot, or someone with no activity.

### Limits

- **Size.** `data.json` is about 7 MB. An agent that can run code can load it and use the recipes. One that cannot may not manage it.
- **No query API or search.** Everything is a file.
- **The format may change.** `schema_version` is 1, and a change that breaks a reader raises it. Until someone needs a promise, changes can come without notice.

### Access

The Pages site is private for now, and GitHub does not accept an API token there: a plain request ends at a login page. Until it is public, an agent can use either route:

- **A signed-in browser.** An agent that drives a browser where the user is signed in can read the files.
- **The nightly workflow's files.** They are the same files, downloaded with the GitHub CLI. This needs read access to the repository, and GitHub keeps them for a limited time.

  ```
  RUN=$(gh api "repos/dsx-ai-factory/dsx-os-devstats/actions/artifacts?name=github-pages&per_page=1" --jq '.artifacts[0].workflow_run.id')
  gh run download "$RUN" --repo dsx-ai-factory/dsx-os-devstats -n github-pages
  ```

  The download is `artifact.tar`, with every published file in it. The first command asks for the latest artifact, not the latest run, because one of the two nightly runs skips publishing and has none.

Once the site is public, every file is a plain HTTPS GET with no sign-in, and `llms.txt` at the site root is the entry point. Switching the Pages site to public is a separate step from making the repository public.

## What is planned

| Step | What it adds | Status |
|---|---|---|
| **Look up** ([#120](https://github.com/dsx-ai-factory/dsx-os-devstats/issues/120)) | Small indexes and lookups per person, company and repo, so an agent does not download all of `data.json` | Not built. Starts only if Read shows where agents struggle |
| **Ask** ([#121](https://github.com/dsx-ai-factory/dsx-os-devstats/issues/121)) | A small MCP server that runs on the user's machine and reads the published files (over HTTPS once the site is public, from the latest workflow artifact before then), so an agent without code execution gets answers through tools | Not built |

A hosted service with its own model is not planned: it would send contributor data to a model provider, which the privacy review did not cover, so it needs a review first.

## People in the data

`contributors` lists individual people, each with the company shown for them and the signal behind it ([affiliation](affiliation.md)). `data.json` holds more per person than the dashboard's contributors table: the counts per kind, the full repo list, first activity, daily activity per repo, a country when the profile names one, and employer history ([schema.md](schema.md) lists every field). The page loads the same file, so anyone who can open the dashboard can read them. Comment text and profile text are never stored; only the country is kept from a profile location. A person who asks to be left out is removed from every file ([Leaving the dashboard](affiliation.md#leaving-the-dashboard)).

Please treat the data accordingly: answer questions about the numbers and about who contributes, but do not use it to build profiles of individuals beyond what the dashboard shows.
