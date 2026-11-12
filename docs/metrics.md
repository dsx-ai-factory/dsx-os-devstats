# What counts as a contribution

**Contribution = commit + pull request opened**, per contributor, since the collector's `--since` date (default 2025-01-01).

| Metric | Definition |
|---|---|
| Commits | Commits in each repo's default-branch history, attributed to the commit author's GitHub login (or email when the author has no linked account) |
| PRs | Pull requests the person opened, in any state (open, closed or merged) |
| Merged | The subset of their PRs that were merged |
| Contributions | Commits + PRs. Used to rank companies and size the heatmap |

Not counted yet: issues, comments, reviews (see issue #1), and bots (`dependabot`, `renovate`, `github-actions`, `[bot]` accounts).

**Known caveat:** a squash-merged PR produces one commit and one PR, so it counts as two contributions. Read the Commits
and PRs columns separately when that matters. A stricter definition (for example merged PRs only) is a possible change.

## Contributor types

- **NVIDIA:** company is listed in `internal_companies`.
- **External company:** any other company that could be identified.
- **External contributors (no company identified):** no company signal was found for the person, so they are shown as
  external but kept separate from confirmed companies. Some may be NVIDIA employees using private emails. Each person's
  "Basis" shows how their company was determined; see [affiliation](affiliation.md).

The "external share" KPI counts both external groups.
