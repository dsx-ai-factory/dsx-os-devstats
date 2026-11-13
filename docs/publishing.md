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

## Limiting a run

When starting the workflow by hand, put options for `devstats.py` in the **args** box, for example
`--repos nvkr community` to collect only two repos. Leave it empty for a full run.

## Schedule

GitHub schedules run in UTC only, so the workflow lists both 07:07 and 08:07 UTC and a `gate` job lets through whichever
one falls in the midnight hour in `America/Los_Angeles`; the other run exits immediately. GitHub may start scheduled runs
a few minutes late, which the one-hour window absorbs. Scheduled workflows are paused after 60 days without repository
activity; push a commit or run the workflow by hand to wake it.

## Failure alerts

- **Email:** GitHub emails the person who last edited the schedule when a scheduled run fails. In
  **Settings → Notifications → Actions**, choose email with "Failed workflows only".
- **Slack:** the `notify` job in `pages.yml` posts the run link to a channel when the run fails. It needs the repository
  secret `SLACK_WEBHOOK_URL`; without it the job does nothing. To create the webhook, make a Slack app with only
  **Incoming Webhooks** turned on (no commands or events), add a webhook for the channel, and save its URL as the secret.
  The URL works like a password. The message is plain text: `DSX OS DevStats refresh failed: <run link>`.
- **Testing:** start the workflow by hand with `--not-a-real-flag` in the **args** box. The run fails before anything is
  deployed, so the live page is unchanged, and the message arrives in the channel.
