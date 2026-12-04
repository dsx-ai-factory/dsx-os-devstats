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
   made in GitHub's editor ([affiliation](affiliation.md#declaring-affiliations)); with this on, those commits carry the
   `Signed-off-by` line and pass the `DCO` check.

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
