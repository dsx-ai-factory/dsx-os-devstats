# Publishing

`.gitlab-ci.yml` runs the tests on every pipeline and, for scheduled or manual pipelines, refreshes the data and
publishes the site with GitLab Pages.

Setup:

1. Add a masked `GITHUB_TOKEN` CI/CD variable (SSO-authorized for `dsx-ai-factory`).
2. Make sure the project has a runner that can pull `python:3.12-slim`.
3. Run a pipeline manually, then add a pipeline schedule (e.g. daily).
4. Check the project's Pages access level matches who should see the dashboard.
