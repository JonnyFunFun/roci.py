# Application tests

Install the normal runtime dependencies, then run from the repository root:

```bash
python -m pip install -r requirements.txt
python -m unittest discover -s tests -v
```

The suite uses Python's standard `unittest` library; no test-specific packages
are required. Test sites, generated output, and deployment records are created
in temporary directories and removed after each test. No existing site config,
content, or output is modified. Deployment tests use local recording scripts or
mock the external command runner; they never upload files or need credentials.

The tests cover configuration, Markdown, content visibility and bundles,
templates and assets, feeds and discovery files, atomic rebuilds, CLI commands,
link checking, and deployment targets. The three included themes also get a
build and link check under a base path. Tests verify live-reload injection but
do not start the long-running HTTP server or its file watcher.

For one group of tests:

```bash
python -m unittest tests.test_cli.DeploymentTests -v
```

The separate documentation-builder tests remain available with:

```bash
python -m pip install 'packaging>=24.0'
python -m unittest discover -s .github/scripts -p 'test_*.py'
```

This also runs the release-version policy tests. Release build and branch rule
setup instructions live in [the CI guide](../.github/CI.md).
