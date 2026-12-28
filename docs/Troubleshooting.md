# Troubleshooting

## A command cannot find the site or its dependencies

If the error says `no site.yml`, copy `site.example.yml` to `site.yml` and run
from that directory. When working elsewhere, pass `--root` before the command:

```bash
python /path/to/roci.py --root /path/to/site build
```

The root must contain `content/` and `themes/<selected-theme>/`. A theme installed
beside the executable is not automatically available to another site root.

For a missing Python dependency, activate the environment you installed into
and run `python -m pip install -r requirements.txt` with that same interpreter.
For a missing timezone database, install `tzdata` in that environment. Check
timezone spelling in `site.yml`, for example `America/New_York`.

## A post does not appear

Check the front matter and location:

- `draft: true` or `published: false` hides content from ordinary builds.
  Preview it with `serve --drafts`.
- A future post date also needs `--future`, even if drafts are enabled.
- `unlisted: true` keeps a post out of listings, feeds, search, and sitemap.
  Open its URL directly to check whether it was rendered.
- Files or directories beginning with `.` or `_` inside `content/` are skipped.
- Posts belong under the configured posts directory, normally `content/posts/`.
  A Markdown file elsewhere is treated as a page instead.

If the post is visible locally but absent after publishing, build again without
preview flags and verify the publication date in the site's configured timezone.
Changing a date does not automatically trigger a build on your host.

## The home page has no pagination

Look for `content/index.md`, or another page with `permalink: /`. A content page
at `/` disables the generated home listing and its pagination. Remove that
override to restore the normal index, or use the archive to list posts from
your [custom home page](Configuration.md#build-a-custom-home-page).

## A build reports a duplicate URL

Two documents, an alias, or a generated listing may claim the same output file.
For example, a page at `/archive/` can collide with the configured archive
special page. Check `permalink`, `redirect_from`, and `special_pages`, as well
as duplicate post slugs within the same month. The later output wins, so resolve
the collision instead of relying on build order.

## Images or styles are missing

Run `python roci.py check` and inspect the reported source page and URL. Shared
images belong under `static/`; a file at `static/img/logo.svg` is served as
`/img/logo.svg`, without `static` in its URL. Bundle images belong beside the
post's `index.md` and can use relative paths.

The bundled themes reference site-specific images that are not supplied by the
generator. See [Getting started](Getting-started.md) for those paths. Expanse
also offers WebP avatar sources; supply `static/img/avatar-128.webp` and
`static/img/avatar-640.webp`, or remove the corresponding `<source>` elements
if you use only PNG avatars.

If only a deployed subdirectory site is broken, check `base_path` and use
`url_for` or `asset_url` for internal template URLs. Local `serve` always uses
an empty base path, so run `check --base-path /blog` to validate that deployment
case. Raw HTML URLs in Markdown are not automatically prefixed.

## Search does not return a page

Search requires JavaScript and the generated search JSON. Open `/search.json`
(under your base path if configured) and confirm the page is present. A post
must be included and listed, and the document must not have `search: false`.
Standalone pages are indexed by default.

Only the first `search.text_length` characters of each document's plain-text
body are indexed. Increase that setting and rebuild if important text falls
beyond the limit. Search behavior comes from the theme's JavaScript; the
included themes expect every word in the query to match somewhere in an entry.

## Changes do not show up in the browser

Use `serve` while editing. A plain HTTP server serves existing files without
building them. The live preview writes to `.roci/serve/`; production builds
write to `_site/` by default. Make sure you are viewing the output you rebuilt.

If a rebuild fails, read the terminal error before refreshing. Check YAML
indentation, quote titles containing a colon, and check that Jinja blocks are
closed. Theme asset changes need a rebuild to copy the files and update their
hashes. If production files are correct but the browser still shows old output,
check your host's or CDN's cache.

## Deployment lists targets but uploads nothing

Set `deploy.default` or name a target explicitly. `--dry-run` intentionally
prints commands without executing them. Deployment tools such as `rsync` must
be installed separately, and their credentials must work in the environment
running the command. Start with `python roci.py deploy --dry-run` to inspect
the selected commands and output paths, then follow [Using roci.py](Using-roci.md).
