# Publishing

`.gitlab-ci.yml` runs the tests on every pipeline and, for scheduled or manual pipelines, refreshes the data and
publishes the site with GitLab Pages.

Setup:

1. Add a masked `GITHUB_TOKEN` CI/CD variable: a classic token with no scopes, SSO-authorized for `dsx-ai-factory` (see [development](development.md#github-token)). CI does not use `.env`.
2. Jobs request the `os/linux` and `type/docker` tags and run on the shared Linux runners, which must be enabled for the project.
3. Run a pipeline manually, then add a pipeline schedule (e.g. daily).
4. Check the project's Pages access level matches who should see the dashboard.

## Limiting a run

Set the `DEVSTATS_ARGS` variable when starting a pipeline to pass options to `devstats.py`, for example
`--repos nvkr community` to collect only two repos. Leave it unset for a full run.
