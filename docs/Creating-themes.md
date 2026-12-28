# Creating themes

A theme is a directory under `themes/`. It supplies Jinja2 templates, static
assets, optional data, and optional configuration defaults. There is no plugin
registration or asset compilation step.

## Start from an included theme

The quickest way to create a complete theme is to copy an existing one:

```bash
cp -R themes/paper themes/my-theme
```

Set `theme: my-theme` in `site.yml`, then run `python roci.py serve --drafts`.
`expanse`, `paper`, and `terminal` are working examples of the same template
contract with different styling.

```text
themes/my-theme/
├── theme.yml
├── templates/
│   ├── base.html
│   ├── index.html
│   ├── post.html
│   ├── page.html
│   ├── taxonomy.html
│   ├── term.html
│   ├── archive.html
│   ├── search.html
│   ├── 404.html
│   └── partials/macros.html
├── assets/
│   ├── css/main.css
│   └── js/search.js
└── data/quotes.yml
```

`theme.yml` uses the same keys as `site.yml` and supplies defaults; site settings
take precedence. For example:

```yaml
highlight_style: friendly
special_pages:
  /archive/: archive.html
  /search/: search.html
  /404.html: 404.html
```

## Template selection

| Output | Template selection | Extra context |
| --- | --- | --- |
| Content document | `<layout>.html`, then `<kind>.html`, then `page.html` | `page` is a Document |
| Automatic home/listing pages | `index.html` | `paginator` |
| Taxonomy overview | `taxonomy.html`, if present | `taxonomy` |
| Taxonomy term | `<taxonomy-key>_term.html`, then `term.html` | `taxonomy`, `term` |
| Special page | Template named in `special_pages`, if present | Synthetic `page` |

An empty site still needs `index.html` unless a content page owns `/`. A theme
using tags needs a term template once tagged posts exist. Provide `post.html`
and `page.html` for normal content. `base.html` and partials are conventions;
the generator does not require their names.

Site-level `templates/` takes precedence over theme templates, including
templates used by `{% extends %}` and `{% include %}`. To customize just one
page type, copy its template there instead of duplicating the whole theme.

## A small working base

Create `templates/base.html` inside your theme:

```html
<!doctype html>
<html lang="{{ site.language }}">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{{ page.title or site.title }}</title>
  <link rel="canonical" href="{{ abs_url(url) }}">
  <link rel="stylesheet" href="{{ asset_url('assets/css/main.css') }}">
  <link rel="stylesheet" href="{{ asset_url('assets/css/highlight.css') }}">
</head>
<body>
  <header><a href="{{ url_for('/') }}">{{ site.title }}</a></header>
  <main>{% block content %}{% endblock %}</main>
</body>
</html>
```

Then `page.html`:

```html
{% extends "base.html" %}
{% block content %}
<article>
  <h1>{{ page.title }}</h1>
  {{ page.content | safe }}
</article>
{% endblock %}
```

`post.html` can extend `page.html` initially. In `index.html`, use the paginator:

```html
{% extends "base.html" %}
{% block content %}
{% for post in paginator.posts %}
  <article>
    <h2><a href="{{ url_for(post.url) }}">{{ post.title }}</a></h2>
    <p>{{ post.summary }}</p>
  </article>
{% else %}
  <p>No posts yet.</p>
{% endfor %}
{% if paginator.prev_url %}
  <a href="{{ url_for(paginator.prev_url) }}">Newer posts</a>
{% endif %}
{% if paginator.next_url %}
  <a href="{{ url_for(paginator.next_url) }}">Older posts</a>
{% endif %}
{% endblock %}
```

Create `assets/css/main.css` before building. When retaining default tag
taxonomies, also copy `taxonomy.html` and `term.html` from an included theme and
adapt their partial imports, or write your own term templates.

## Context reference

Every template receives `site`, `page`, and `url`. `url` is the current output
URL without `base_path`. On generated listings and special pages, `page` is a
small mapping containing a title, not a full content Document.

| Object | Useful properties |
| --- | --- |
| `site` | Config keys, `config`, `version`, `dev`, `build_time`, `data`, `taxonomies` |
| `site.posts` | Listed, included posts, newest first |
| `site.all_posts` | Included posts, including unlisted; excluded drafts/future posts are still absent |
| `site.pages` | Included standalone pages, sorted by metadata `weight`, then title |
| `page` (Document) | `title`, `url`, `kind`, `slug`, `date`, `updated`, `meta`, `content`, `excerpt`, `summary`, `toc`, `words`, `reading_time`, `tags`, `terms`, `older`, `newer` |
| `paginator` | `page`, `total_pages`, `posts`, `prev_url`, `next_url`, `pages` (`n`, `url` pairs) |
| `taxonomy` | `key`, `label`, `url`, `terms` mapping, `by_count`, `by_name` |
| `term` | `taxonomy` key, `name`, `slug`, `url`, `posts`, `count` |

`page.tags` contains Term objects, not strings. Other taxonomies are accessible
through `page.terms['categories']`, for example. Each TOC entry contains `level`,
`id`, and `text`. Adjacent-post links use listed posts only.

Jinja's HTML/XML autoescaping is enabled. Apply `|safe` to rendered content or
excerpts when inserting their HTML; ordinary metadata should remain escaped.
Missing values use chainable undefined behavior, so check optional fields.

## Helpers and filters

| Helper | Purpose |
| --- | --- |
| `url_for(path)` | Add `base_path`; external URLs and fragments pass through |
| `abs_url(path)` | Add the configured origin and base path |
| `asset_url(path)` | Add base path and a content hash query string for a copied asset |
| `now()` | Current timezone-aware datetime |
| `stardate(dt)` | Numeric stardate; argument defaults to now |

Document URLs do not include `base_path`. Always use URL helpers when emitting
internal links and assets from templates, including navigation. The `url_for`
and `abs_url` helpers are also filters.

Additional filters are `date('%Y-%m-%d')`, `isodate`, `stardate`, `slugify`,
`excerpt(length)`, `striphtml`, and `pick(key)`. `excerpt` limits characters at a
word boundary. `pick` chooses an item deterministically from a sequence using a
key, such as `site.data.quotes | pick(url)`.

## Assets, data, and search

Theme `assets/` files are copied to `/assets/`; there is no Sass, JavaScript
bundler, or minifier. Hidden files are skipped. Site `static/` files copy after
theme assets, so `static/assets/css/main.css` overrides the theme stylesheet.
Generated `/assets/css/highlight.css` is written after those copies when
highlighting CSS is enabled.

Style the HTML emitted for code blocks, `.highlight`, `.code-block`,
`.code-head`, `.alert` and its type modifiers, `.table-wrap`, and
`.heading-anchor`. Inspect an included theme and built output for the full markup.
`highlight_style: none` omits generated CSS; remove the corresponding link or
provide a replacement stylesheet.

Theme `data/` works like [site data](Configuration.md). A theme can supply
fallback data, such as quotes, which the site can replace by name.

The generator writes search JSON; a theme implements the UI. Copy the included
`search.html` and `assets/js/search.js` together as a reference. If you change
`search.path`, update any hard-coded search endpoint in the theme's JavaScript.

## Validate a theme

Preview a site with posts, tags, an empty listing, a standalone page, a bundled
image, code fences, tables, callouts, and enough posts for pagination. Check the
archive, search, 404 page, and custom layouts.

```bash
python roci.py check --drafts --future
python roci.py check --drafts --future --base-path /preview
```

Resolve missing assets and ensure helpers preserve links under a base path.
The bundled themes reference a favicon and social card that sites must supply;
see [Getting started](Getting-started.md).

## Add a layout for one kind of page

For a project page with a repository link, create `templates/project.html` at
the site root. This example uses the `content` block provided by the included
themes' `base.html`:

```html
{% extends "base.html" %}
{% block content %}
<article>
  <h1>{{ page.title }}</h1>
  {{ page.content | safe }}
  {% if page.meta.repository %}
  <p><a href="{{ page.meta.repository }}">View the repository</a></p>
  {% endif %}
</article>
{% endblock %}
```

Select it in `content/projects/observatory.md`:

```markdown
---
title: Observatory
layout: project
repository: https://example.com/observatory
---

A small telescope controller built with Python.
```

The result is `/projects/observatory/`. To ship the layout with a reusable theme,
put `project.html` in that theme's `templates/` instead. Keep the template name
and the front-matter `layout` value in sync: an unknown layout falls back to the
normal page or post layout rather than failing the build.

## Render structured data

Use data files for repeated information that is easier to maintain separately
from prose. For example, save this as `data/projects.yml`:

```yaml
- title: Observatory
  url: /projects/observatory/
  description: A telescope controller.
```

Render it in a template with:

```html
<ul>
{% for project in site.data.projects %}
  <li>
    <a href="{{ url_for(project.url) }}">{{ project.title }}</a>
    <p>{{ project.description }}</p>
  </li>
{% endfor %}
</ul>
```

Data files do not create content pages. Create each destination page separately
and run `check` to catch missing links. The same data can be used in a Markdown
page with `jinja: true`.
