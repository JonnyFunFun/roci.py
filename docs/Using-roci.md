# Using roci.py

Run commands from the site root, which must contain `site.yml`, `content/`, and
the selected `themes/<name>/` directory. For a different root or config file,
put the global options **before** the command:

```bash
python roci.py --root /path/to/site --config site.production.yml build
python roci.py --help
python roci.py build --help
python roci.py --version
```

`--config` is relative to the site root. A separate site root needs its own copy
of the theme; themes are not resolved relative to the `roci.py` executable.

## Build and preview

```bash
python roci.py build
python roci.py build --url https://example.com --base-path /blog --output public
python roci.py serve --drafts --future
```

`build` creates `_site/` by default. It stages a complete build beside the output
and swaps it into place on success. `--quiet` (`-q`) suppresses the build summary.
`--drafts` and `--future` independently include draft and future posts; regular
builds exclude both.

`serve` builds first, watches the config, content, templates, theme, static files,
and data, and rebuilds on changes. Browser reload uses polling. Options:

| Option | Meaning |
| --- | --- |
| `--host 127.0.0.1` | Bind address; use `0.0.0.0` to allow network access |
| `--port 4000` | HTTP port |
| `--drafts` | Include drafts |
| `--future` | Include future posts |
| `--no-reload` | Disable browser reload injection |
| `--verbose`, `-v` | Log HTTP requests |

`serve` does not accept the build options `--url`, `--base-path`, or `--output`.
It always uses its local server URL, an empty base path, and `.roci/serve/` for
output. To test a hosting subdirectory, use `build` or `check --base-path /blog`.

## Check links

```bash
python roci.py check
python roci.py check --drafts --future --base-path /blog
```

`check` rebuilds the site, then inspects HTML `href` and `src` attributes for
missing internal files and directory indexes. It returns a nonzero status if
links are broken. It accepts the same build options as `build`, except `--quiet`.
It skips external URLs and does not validate heading fragments, CSS URLs, or
JavaScript-generated links. Link to published URLs, not Markdown source files.

## Deploy

See [Deploying a site](Deploying.md) for a walkthrough, target selection,
URL overrides, and troubleshooting upload commands.

Deployment runs shell commands you configure in `site.yml`:

```yaml
deploy:
  default: [production]
  targets:
    production:
      description: My web server
      command: 'rsync -avz --delete "{output}/" user@example.com:/var/www/site/'
    preview:
      url: https://example.com
      base_path: /preview
      command: 'rsync -avz "{output}/" user@example.com:/var/www/preview/'
```

Install the selected deployment tool and configure its credentials separately.
Quote `{output}` in commands if paths may contain spaces.

```bash
python roci.py deploy --dry-run
python roci.py deploy production
python roci.py deploy preview production
python roci.py deploy --all
```

Without target arguments, `deploy.default` selects the targets. With no default
targets, the command lists the available targets instead. `--dry-run` prints
commands without building or executing them. `--keep-going` continues after a
target fails. `--no-build` reuses existing normal output; targets with `url` or
`base_path` overrides still get separate builds in `.roci/deploy/<target>/`.

Command substitutions are `{output}` (absolute directory), `{target}`, and
`{url}`. Commands run from the site root with `ROCI_OUTPUT`, `ROCI_TARGET`, and
`ROCI_URL` in the environment. Escape other literal braces as `{{` and `}}`.

For a GitHub Pages project site, set `url: https://OWNER.github.io` and
`base_path: /REPOSITORY`. Use `base_path: ""` for a domain-root site.

## Clean generated files

```bash
python roci.py clean
```

This deletes the configured output directory and `.roci/`, including preview
and deployment builds. Keep authored content outside those directories.

## Review a release before uploading

Run a normal link check to validate the content that will be published, then
serve the generated files if you want to inspect the production build:

```bash
python roci.py check
python -m http.server 8000 --directory _site
```

Open `http://localhost:8000/`. This server does not watch files or rebuild;
rerun `build` or `check` after changes. Unlike `serve`, this preview uses the
production output and keeps the configured canonical URLs.

If the production site uses `base_path: /blog`, serve a parent directory that
contains the output as `blog/`, or review it on a staging host with that same
path. Serving `_site/` at the local root will not make `/blog/assets/...`
resolve correctly.

Review the home page, a post, a standalone page, tag listings, search, and any
older pagination pages. Check `/feed.xml`, `/search.json`, and `/sitemap.xml`
when enabled. Once the output is ready, upload its contents or run your chosen
deployment target. Keep the source files and config so the site can be rebuilt.
