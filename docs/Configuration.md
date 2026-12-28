# Configuration

Copy `site.example.yml` to `site.yml` to start. Configuration is merged in this
order: built-in defaults, selected theme's `theme.yml`, site config, CLI
overrides. Nested mappings merge recursively; lists and scalar values replace
earlier values. The theme is selected by the site's `theme` setting.

## Identity and URLs

```yaml
title: My journal
tagline: Notes from the workshop
description: Projects, experiments, and stories.
url: https://example.com
base_path: ""
language: en
timezone: UTC
theme: paper
author:
  name: Alex
  email: alex@example.com
nav:
  - title: Home
    url: /
  - title: About
    url: /about/
```

`url` supplies the origin for canonical links, feeds, and sitemap entries.
`base_path` supplies a hosting subdirectory, such as `/blog`; do not include it
again in content URLs, navigation, or permalinks. `timezone` is an IANA timezone
such as `America/New_York` and controls naive dates and publication-time checks.
If the platform lacks a timezone database, install the Python `tzdata` package.

Navigation is theme-rendered. Adding an item does not create its destination.
Extra configuration keys are accessible to templates through `site.<key>` or
`site.config`.

## Directories and exclusions

| Setting | Default | Purpose |
| --- | --- | --- |
| `content_dir` | `content` | Markdown and companion files |
| `posts_dir` | `posts` | Post directory **inside** `content_dir` |
| `static_dir` | `static` | Files copied to output root |
| `data_dir` | `data` | Site YAML/JSON data |
| `templates_dir` | `templates` | Site overrides of theme templates |
| `output_dir` | `_site` | Generated website; replaced by each build |

Paths are relative to the site root. Themes always live in `themes/<theme>/`.
`exclude` is a list of glob patterns matched against paths relative to the
content or copied asset tree, for example `exclude: ["*.psd", "scratch/*"]`.

Top-level YAML (`.yml` or `.yaml`) and JSON files in the theme's `data/` are loaded
first, followed by site `data/`. A site's file replaces the same data name from
the theme; file contents are not deep-merged. `data/team.yml` becomes
`site.data.team`. Nested data directories are not traversed.

## URLs, pagination, and taxonomies

```yaml
permalinks:
  post: /posts/{year}/{month}/{slug}/
  page: /{path}/
pagination:
  per_page: 8
  path: /page/{n}/
taxonomies:
  tags:
    label: Tags
    path: /tags/
  categories:
    label: Categories
    path: /categories/
```

Post patterns support `{year}`, `{month}`, `{day}`, and `{slug}`; page patterns
support `{path}`. A document's `permalink` overrides the pattern. URLs without
a file extension become directory indexes. Avoid duplicate URLs: later output
wins and the builder warns about the collision.

Page 1 is `/`; subsequent listing pages use `{n}`. An explicit home page in
`content/index.md` disables automatic home pagination. Taxonomy keys correspond
to post front matter (`tags`, `categories`, etc.). Terms receive slugged URLs,
and themes need term templates to render them.

## Rendering and generated outputs

| Setting | Default | Effect |
| --- | --- | --- |
| `words_per_minute` | `230` | Reading-time estimate |
| `summary_length` | `280` | Maximum summary characters, cut at a word boundary |
| `excerpt_separator` | `<!--more-->` | End of explicit excerpt |
| `highlight_style` | `github-dark` | Pygments CSS style; `none` omits generated CSS |
| `feed.path` | `/feed.xml` | Atom feed destination |
| `feed.limit` | `20` | Maximum feed posts |
| `feed.full_content` | `true` | Full rendered body rather than excerpt |
| `sitemap` | `true` | Generate `/sitemap.xml` and default `/robots.txt` |
| `search.path` | `/search.json` | Search data destination |
| `search.text_length` | `4000` | Maximum plain-text content length per search entry |

Themes may change these defaults; Paper uses `highlight_style: friendly`.
If you disable generated highlighting CSS, update templates that reference it.
The search index contains listed posts and pages; a search UI and JavaScript
are supplied by the theme. Feed entries use listed posts. A file at
`static/robots.txt` overrides the generated robots file.

The default `special_pages` mapping is:

```yaml
special_pages:
  /archive/: archive.html
  /search/: search.html
  /404.html: 404.html
```

These pages render only if the template exists. To disable an entry inherited
from defaults, set its value to `null`. An empty mapping does not clear inherited
keys because mappings merge. Configure your web host to use `/404.html` for
missing pages.

See [Creating themes](Creating-themes.md) for template behavior and
[Using roci.py](Using-roci.md) for deployment configuration.

## Build a custom home page

Create `content/index.md` when you want a welcome page instead of the default
paginated post index. For example:

```markdown
---
title: Welcome
jinja: true
---

Notes on the things I build and learn.

## Recent writing

{% for post in site.posts[:5] %}
- [{{ post.title }}]({{ post.url }})
{% endfor %}

[Browse all posts](/archive/)
```

This page uses the theme's `page.html` layout. Its Markdown links receive the
normal base-path rewriting, so use `post.url` directly in the Markdown body.
The default archive remains available when its template is present. A custom
home page disables all automatic home pagination, including `/page/2/`; use
the archive or a custom template to expose the rest of your posts.

## Control discovery outputs

To exclude a document from search while keeping it linked on the site, add
`search: false` to its front matter. `sitemap: false` independently excludes it
from the sitemap. These flags do not prevent access to the page.

To stop generating a feed or search index entirely, set `feed: false` or
`search: false` in `site.yml`. Remove related links and UI from your templates
as well; the bundled themes expect these features to be enabled. Setting
`sitemap: false` stops both the generated sitemap and default robots file,
but does not remove a robots file supplied through `static/`.
