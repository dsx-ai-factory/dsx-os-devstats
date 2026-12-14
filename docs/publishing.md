# Publishing

Two GitHub Actions workflows in `.github/workflows/`:

- `test.yml` runs the unit tests on every push and pull request.
- `pages.yml` refreshes the data and publishes the site with GitHub Pages every night at midnight Pacific time, and on demand from the
  Actions tab ("Run workflow").

Setup:

1. In the repository settings, set **Pages → Source** to **GitHub Actions**.
2. Optional but recommended: add a repository secret `DEVSTATS_GITHUB_TOKEN`, a classic token with no scopes,
   SSO-authorized for the orgs being read (see [development](development.md#github-token)). Without it the workflow uses
   its own token, which has a lower API rate limit. The workflow never uses `.env`.
3. Optional: add a repository secret `SLACK_WEBHOOK_URL` to get a Slack message when a run fails (see
   [Failure alerts](#failure-alerts)).
4. Run the workflow once by hand, then leave the schedule to refresh it.
5. Check the Pages visibility matches who should see the dashboard.
6. Under **Settings → General → Commits**, tick **Require contributors to sign off on web-based commits**. Affiliation fixes are
   made in GitHub's editor ([affiliation](affiliation.md#declaring-your-affiliation)); with this on, those commits carry the
   `Signed-off-by` line and pass the `DCO` check.

## What a run does

The four steps of [architecture](architecture.md), as the Actions log labels them:

1. **Collect**, the only slow step. It fetches what changed (or everything, see below). The cache wraps it: **Cache: restore** puts
   `data/raw` from the previous run back before it, and **Cache: save** stores it again after, even if Collect stopped part-way, so the
   repos it finished are not fetched again.
2. **Aggregate** builds `site/data.json`, in a few seconds.
3. **Summarize** builds `site/pulse.json`, `site/pulse.md` and `site/pulse.svg`, in a few seconds.
4. **Publish** uploads the site files, waits until GitHub lists the upload, then deploys them to GitHub Pages.

The dashboard is live when the deploy step succeeds, a few seconds after Collect ends; a browser can show the old page for a minute
or two. If the deploy fails (it has happened on GitHub's side), the workflow waits a minute and tries it once more. If that fails too, the old page stays and the collected data is already in the cache, so
start a new run (not **Re-run failed jobs**: that uploads a second `github-pages` artifact and the deploy refuses two). If the saved data qualifies (a finished full run under 24 hours old, for the same repositories and starts; see
"Refreshing after a config change"), the run only rebuilds and deploys, in about a minute. Otherwise, for example after a run limited
with **args**, it fetches as usual.

## Runs one at a time

Only one publish runs at once. One that is already going is never cancelled: if another is approved meanwhile (the nightly
schedule, or a manual run), it waits for the first to finish. GitHub keeps one waiting publish, so a newer one replaces it. The
check that lets only the midnight schedule through runs first, outside that queue, so a schedule that is skipped never takes the
waiting place and the check reads the time of its own schedule even when a publish is still going.

## Limiting a run

When starting the workflow by hand, put options for `devstats.py` in the **args** box, for example
`--repos nvkr community` to collect only two repos. Leave it empty for a full run.

## Refreshing after a config change

A run started by hand does not fetch anything when the last run was a finished full run (not a smoke test with `--max-pages` or
`--skip-users`) less than 24 hours ago, for the same repositories and `start` date, and all the saved repository files are still there (see
[architecture](architecture.md#incremental-collection-and-the-cache-rules)). If any of that differs, for example the last run
collected only some repositories through **args**, the run fetches as usual. A skipped run still rebuilds the page from the saved
data, so a change to `config/affiliations.yml` shows up after a plain manual run in about a minute; `--force` in **args** is not
needed for it.

## Collecting older history

Each repository is collected from its own beginning, with no limit, unless `config/repos.yml` sets a `start` (see
[development](development.md)). To change how far back a repository goes, change its `start` in a pull request.

- The next run, the nightly or one started by hand, fetches in full only the repositories whose `start` changed. The others stay
  incremental.
- A run that fetches a lot is long: the first full collection of all 59 repositories, back to 2017, took 1 h 47 min. Start it by hand
  if you want to watch it. A scheduled run that arrives meanwhile waits (see "Runs one at a time").
- If it stops at the API rate limit, run it again: the repositories it finished are kept. Contributor profile lookups are capped at 300
  per run, so company attribution for newly seen people fills in over several runs.

## Schedule

GitHub schedules run in UTC only, so the workflow lists both 07:07 and 08:07 UTC and a `gate` job lets through whichever
one falls in the midnight hour in `America/Los_Angeles`; the other run exits immediately. GitHub may start scheduled runs
a few minutes late, which the one-hour window absorbs. Scheduled workflows are paused after 60 days without repository
activity; push a commit or run the workflow by hand to wake it.

## Failure alerts

- **Email:** GitHub emails the person who last edited the schedule when a scheduled run fails. In
  **Settings → Notifications → Actions**, choose email with "Failed workflows only".
- **Slack:** the `notify` job posts the run link to a channel when a run fails. It needs the secret `SLACK_WEBHOOK_URL`
  (an Incoming Webhook from a Slack app with no other features; treat the URL like a password). Without it the job does
  nothing.
- **Testing:** run the workflow by hand with `--not-a-real-flag` in **args**. It fails before deploying, so the live page
  is unchanged.
