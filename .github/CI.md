# CI, releases, and documentation publishing

| Workflow | Runs on | Does |
| --- | --- | --- |
| `tests.yml` | every push and pull request | Application tests on Python 3.9, 3.12, and 3.14 |
| `documentation.yml` | changes to docs or CI scripts, or manually | Validates `docs/`; publishes it to the wiki from the default branch |
| `release.yml` | pushes and pull requests to `master`, or manually | Builds binaries; from `master`, publishes to PyPI and GitHub Releases |

## One-time setup

Do this **before the first push of `master`**: that push starts a real release
of the current `__version__`.

1. **Default branch.** Use `master`. The release workflow and ruleset name it.
2. **PyPI trusted publishing.** On PyPI, open Account settings, then Publishing,
   and add a pending publisher (or a publisher on the existing project):
   - PyPI project name: `roci-py`
   - Owner: `JonnyFunFun`
   - Repository: `roci.py`
   - Workflow name: `release.yml`
   - Environment name: leave empty

   Without it, the "Publish release" job fails and no GitHub release is created.

After the first push:

3. **Wiki.** Enable Wikis in the repository settings and create the first page in
   the web UI. GitHub does not create the wiki's Git repository until then.
4. **`WIKI_TOKEN`.** Create a classic personal access token with the
   `public_repo` scope (`repo` for a private repository). Add it under Settings,
   Secrets and variables, Actions, as `WIKI_TOKEN`.
5. **Publish the docs.** Run the Documentation workflow from the Actions tab.
   Without the token, publishing is skipped with a warning and the run still
   passes. Publishing replaces the wiki's contents with `docs/`, so edit the
   documentation there, not in the wiki.
6. **Branch rules.** Under Settings, Rules, Rulesets, import
   `.github/master-ruleset.json`. It requires pull requests and the
   "Release ready" check for `master`.

## Releasing

Change `__version__` in `roci.py` in every pull request into `master`; the
version check rejects an unchanged or already tagged version. Merging the pull
request publishes the release. PyPI versions cannot be reused.

To retry a failed release, re-run its failed jobs, or run "Binary release"
manually on `master` while it still points at the same commit.

## Maintenance

The release workflow builds on `ubuntu-22.04`, which keeps the Linux binary
compatible with older distributions. GitHub is retiring that image: move to a
newer runner (or build in an older container) before April 2027.
