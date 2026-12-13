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

- **"How many PRs were merged in the last 30 days?"** Read `windows.last_30_days.merged_prs` in `pulse.json`, or the Last 30 days section of `pulse.md`. No other file is needed.
- **"Is `<github id>` in the report, and which repos does it contribute to?"** Find the person in `contributors` in `data.json` (compare logins in lower case). Their `repos` lists the repos. If there is no row, the login is not in this report: no activity in the tracked repos, a bot, or a person who asked to be left out.
- **"Is `<company>` contributing to these repos?"** Take the `contributors` of that company and read their `repos`. `activity.merged` gives their merged PRs per repo.

[schema.md](schema.md) has a short script for each.

### Limits

- **`data.json` is large** (about 7 MB), because it is everything. An agent with code execution can load it and run the recipes. An agent that cannot run code may not manage it.
- **Access.** Today the Pages site is private, and GitHub does not accept an API token there: a plain request ends at a login page. Until the site is public, an agent can read the files through a browser session where the user is signed in, or from the files the nightly workflow publishes: `gh run list --repo dsx-ai-factory/dsx-os-devstats --workflow pages.yml --limit 1` gives the latest run and `gh run download <run id> --repo dsx-ai-factory/dsx-os-devstats -n github-pages` downloads them (as `artifact.tar`, with every file in it; this needs read access to the repository, and GitHub keeps an artifact for a limited time). Once the site is public, every file is a plain HTTPS GET with no sign-in, and `llms.txt` at the site root is the entry point. Making the repository public does not by itself change the Pages setting, so the site is switched to public as a separate step.
- **No query API and no search.** There is no server. Everything is a file.
- **The format may change.** `schema_version` is 1. Until a consumer needs a promise, it can change without notice. A change that would break a reader raises the version.

## What is planned

| Step | What it adds | Status |
|---|---|---|
| **Look up** ([#120](https://github.com/dsx-ai-factory/dsx-os-devstats/issues/120)) | Small indexes and lookups per person, company and repo, so an agent does not download all of `data.json` | Not built. Starts only if Read shows where agents struggle |
| **Ask** ([#121](https://github.com/dsx-ai-factory/dsx-os-devstats/issues/121)) | A small MCP server that runs on the user's machine and reads the published files (over HTTPS once the site is public, from the latest workflow artifact before then), so an agent without code execution gets answers through tools | Not built |

A hosted service with its own model is not planned: it would send contributor data to a model provider, which the privacy review did not cover, so it needs a review first.

## People in the data

`contributors` lists individual people, each with the company shown for them and the signal behind it ([affiliation](affiliation.md)). `data.json` holds more per person than the dashboard's contributors table: the counts per kind, the full repo list, first activity, daily activity per repo, a country when the profile names one, and employer history ([schema.md](schema.md) lists every field). The page loads the same file, so anyone who can open the dashboard can read them. Comment text and profile text are never stored; only the country is kept from a profile location. A person who asks to be left out is removed from every file ([Leaving the dashboard](affiliation.md#leaving-the-dashboard)).

Please treat the data accordingly: answer questions about the numbers and about who contributes, but do not use it to build profiles of individuals beyond what the dashboard shows.
