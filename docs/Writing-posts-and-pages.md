# Writing posts and pages

## Create content

```bash
python roci.py new post "First contact" --tags "space, exploration"
python roci.py new post "Photo journal" --bundle
python roci.py new post "Release notes" --publish
python roci.py new page "About"
python roci.py new page "Roci project" --path projects/roci
```

Posts use `content/posts/YYYY-MM-DD-slug.md`. `--bundle` creates
`content/posts/YYYY-MM-DD-slug/index.md` instead. `new post` creates drafts unless
`--publish` is given. `new page` creates a page without a draft flag;
`--publish`, `--bundle`, and `--tags` only affect posts. Existing files are never
overwritten by `new`.

Pages mirror their paths: `content/about.md` becomes `/about/`, and
`content/projects/roci.md` becomes `/projects/roci/`. `content/index.md` claims
the home page and disables the automatically paginated home listing.
Files or directories beginning with `.` or `_` under `content/` are ignored.

## Front matter

Start a file with YAML between `---` delimiters:

```markdown
---
title: First contact
date: 2026-01-15T14:30:00+00:00
updated: 2026-01-16T09:00:00+00:00
tags: [space, exploration]
draft: true
summary: A dispatch from the outer planets.
redirect_from:
  - /old-first-contact/
---

The opening paragraph introduces the story.

<!--more-->

## The journey

The rest of the story continues here.
```

| Field | Behavior |
| --- | --- |
| `title` | Display title; falls back to the filename converted to title case |
| `date` | Publication date; falls back to filename date, then file modification time for posts |
| `updated` | Optional updated date used in templates and sitemap |
| `slug` | Override the filename-derived slug |
| `layout` | Template name without `.html`; defaults to `post` or `page` |
| `permalink` | Override the generated URL, for example `/first-contact/` |
| `draft: true` | Exclude unless `--drafts` is used |
| `published: false` | Also marks content as a draft |
| `unlisted: true` | Render a post but exclude it from post listings, feed, search, and sitemap |
| `tags` | List or comma-separated string of tag names |
| `summary`, `description` | Summary text, in that preference order, before falling back to excerpt text |
| `redirect_from`, `aliases` | Old URLs that receive HTML redirects; `redirect_from` takes precedence |
| `sitemap: false` | Exclude this document from the sitemap |
| `jinja: true` | Render the body through Jinja before parsing Markdown |

Unlisted content remains accessible by its URL. Future-date filtering applies
to posts; drafts can be pages or posts. Dates without a timezone use the site's
configured timezone. Use YAML booleans (`false`), not quoted strings (`"false"`).
For standalone pages, use `search: false` and `sitemap: false` to exclude them
from those generated outputs.

`<!--more-->` selects `page.excerpt`; it does not remove the remainder from the
full article. Without a separator, the first paragraph supplies the excerpt.
Summaries are plain text limited by `summary_length`. The theme decides whether
to display the excerpt or summary.

Additional metadata is available as `page.meta.<name>` in templates. The bundled
post templates support `subtitle`, `cover`, `cover_alt`, and `toc: false`.
They display a table of contents when there are at least three headings unless
disabled. These presentation choices belong to the theme.

## Post bundles

A **post bundle** is a folder containing one post's Markdown entry point,
`index.md`, together with the images, downloads, and other files used by that
post. It keeps an article and its supporting files together so you can move or
maintain them as a unit.

An ordinary post is a single file such as
`content/posts/2026-01-15-photo-journal.md`. The bundled version is
`content/posts/2026-01-15-photo-journal/index.md`. Both use the same front matter,
Markdown, layouts, and publication rules. With the default permalink settings,
both produce the same article URL: `/posts/2026/01/photo-journal/`.

### Create a bundle

```bash
python roci.py new post "Photo journal" --bundle
```

The command creates a folder named with today's date and the title slug, then
writes a draft `index.md` inside it. Add your supporting files yourself. For
example, a bundle dated January 15, 2026 could contain:

```text
content/posts/2026-01-15-photo-journal/
├── index.md
├── observatory.jpg
├── images/
│   └── telescope.jpg
└── observing-notes.pdf
```

Write the article and its front matter in `index.md`. Reference supporting
files using paths relative to that file:

```markdown
![The observatory](observatory.jpg)
![The telescope](images/telescope.jpg)

[Download the observing notes](observing-notes.pdf)
```

### What gets published

The builder renders `index.md` as the article and copies its non-Markdown
companion files beside the generated HTML, preserving their subdirectories:

```text
_site/posts/2026/01/photo-journal/
├── index.html
├── observatory.jpg
├── images/
│   └── telescope.jpg
└── observing-notes.pdf
```

The folder's date and slug supply defaults for the article; front-matter
`date`, `slug`, and `permalink` can override them. Companion files follow the
article's final output location, so relative links also work with a custom
permalink. When the post is excluded as a draft or future post, its companion
files are excluded too. Preview a draft bundle with `serve --drafts`, adding
`--future` when its publication date is in the future.

All eligible non-Markdown files in the bundle are copied, even if the article
does not link to them. Keep only files you intend to publish there. Additional
`.md` or `.markdown` files are processed as separate content documents; they
are not copied as downloadable attachments.

### When to use a bundle

Use a bundle for a photo essay, tutorial with diagrams, or article with
downloads. A single Markdown file is convenient for a text-only post. Put
assets used across the site, such as a logo, in `static/` instead of duplicating
them in each bundle.

To convert an existing single-file post, create a folder with the same name
without `.md`, then move the file into it as `index.md`. Preserve its front
matter, move any post-specific assets alongside it, and update their relative
links. The default article URL stays the same when the date and slug stay the
same. Remove the original Markdown file so two posts do not claim that URL.

## Shared images and links

For shared files, put `logo.svg` in `static/img/` and reference
`![Logo](/img/logo.svg)`. `static/` copies directly to the output root.
Non-Markdown files elsewhere in `content/` mirror their paths unless owned by a
post bundle.

Link to another page using its output URL, for example `[About](/about/)`.
Markdown root-relative links and image URLs automatically receive `base_path`.
Relative URLs are left alone; raw HTML URLs do not receive this rewriting.

## Markdown features

CommonMark, tables, strikethrough, raw HTML, smart quotes, heading IDs, lazy-loaded
images, and highlighted code are supported. Use a language name and optional
filename on a code fence:

````markdown
```python:app.py
print("Hello from Rocinante")
```

```python title="app.py"
print("A second caption syntax")
```
````

Callouts use blockquotes:

```markdown
> [!NOTE]
> Images in this post came from the observatory.
```

Other types are `TIP`, `IMPORTANT`, `WARNING`, and `CAUTION`. Labels are
configurable via `alerts`; visual styles come from the theme.

For inline Jinja, set `jinja: true` and write, for example,
`Welcome to {{ site.title }}.`. Jinja runs before Markdown and exposes `site`,
`page`, and the [template helpers](Creating-themes.md). Use it for content you
trust, and wrap literal template expressions in Jinja raw blocks when needed.

## Publish

1. Preview with `python roci.py serve --drafts --future`.
2. Set `draft: false` (and remove `published: false`, if present).
3. Set `date` to the intended publication time.
4. Run `python roci.py check`, resolve missing links, and deploy using
   [Using roci.py](Using-roci.md).

A future date does not schedule a rebuild. Your hosting or CI system must run
a new build after that date for the post to appear.

## Update an existing post without breaking links

Edit the existing Markdown file and add an `updated` date. Changing `title`
alone does not change the URL: the default URL uses the filename slug and the
publication year and month. Renaming the file, changing `slug`, or changing the
publication date can change the URL.

To give a post a new address while keeping old links working:

```yaml
title: First contact, revisited
date: 2026-01-15T14:30:00+00:00
updated: 2026-02-03T10:00:00+00:00
permalink: /stories/first-contact/
redirect_from:
  - /posts/2026/01/first-contact/
```

Add these fields inside the existing front matter. Redirects are generated HTML
pages, rather than HTTP redirect rules; configure server redirects separately
if your host requires them. For bundled posts, relative image links continue to
work because the companion files follow the new output URL.

## Link to sections within an article

Headings receive IDs automatically. `## Equipment list` becomes
`#equipment-list`, so link to it as `[Equipment](#equipment-list)` within the
article or `/stories/first-contact/#equipment-list` from another page. Repeated
headings gain suffixes such as `equipment-list-1`. Use the generated heading
link to confirm the exact ID, especially after renaming a heading.
