# Rocinante (`roci.py`)

> *"She's a legitimate salvage."*

**Rocinante** (`roci.py`) is a small, fast, Jekyll-inspired static site generator written in Python. It compiles a directory of Markdown files and Jinja2 templates into a complete, standalone static website with built-in asset hashing, live-reload local development server, Atom feed, search indexing, sitemap generation, and link checking. `roci.py` was written by a flesh-and-blood human, with the assistance of [Junie](https://junie.jetbrains.com/) providing side support with test coverage and documentation.

## Documentation

Read the [documentation](docs/Home.md) in this repository or browse the
[project wiki](https://github.com/JonnyFunFun/roci.py/wiki).

- [Getting started](docs/Getting-started.md)
- [Using roci.py](docs/Using-roci.md)
- [Deploying a site](docs/Deploying.md)
- [Writing posts and pages](docs/Writing-posts-and-pages.md)
- [Configuration](docs/Configuration.md)
- [Creating themes](docs/Creating-themes.md)
- [Troubleshooting](docs/Troubleshooting.md)

---

## Features

- **Jekyll-like Simplicity**: Familiar directory conventions, front-matter metadata, taxonomies, and layouts.
- **Fast Build Pipeline**: Single-file core generator engine with atomic staging builds.
- **Development Server with Live Reload**: Built-in HTTP server with background file watching and instant browser reloading via polling.
- **Rich Markdown Support**:
  - CommonMark rendering powered by `markdown-it-py`.
  - Pygments syntax highlighting with custom code headers and file name captions (````python:app.py```` or `title="..."`).
  - GitHub-style alert callouts (`[!NOTE]`, `[!TIP]`, `[!IMPORTANT]`, `[!WARNING]`, `[!CAUTION]`).
  - Automatic heading anchor IDs and Table of Contents (TOC) extraction.
  - Image lazy-loading (`loading="lazy"`, `decoding="async"`).
  - Smart quotes, typographer replacements, and responsive table wrappers.
  - Optional inline Jinja2 template rendering within Markdown content (`jinja: true`).
- **Flexible Content Organization**:
  - Standard posts (`content/posts/YYYY-MM-DD-slug.md`) and page bundles (`content/posts/YYYY-MM-DD-slug/index.md` with companion assets).
  - Standalone pages (`content/about.md` &rarr; `/about/`).
  - Direct static file pass-through (`static/` &rarr; `/`).
  - Data files (`data/*.yml` or `data/*.json`) exposed globally to templates via `site.data.<name>`.
- **Taxonomies & Pagination**:
  - Flexible taxonomy system (e.g. `tags`, `categories`) with term counts and alphabetical/frequency sorting.
  - Paginated index views.
- **Built-in Extras**:
  - Atom XML feed (`feed.xml`).
  - XML Sitemap (`sitemap.xml`) and `robots.txt`.
  - JSON search index (`search.json`) for client-side search.
  - URL redirects/aliases (`redirect_from` or `aliases`).
  - Asset hashing for cache busting (`asset_url`).
  - Broken link and missing asset auditing (`roci check`).
  - Configurable multi-target deployment runner (`roci deploy`).

---

## Installation & Requirements

Standalone executables for Windows, Linux, and macOS are available from
[GitHub Releases](https://github.com/JonnyFunFun/roci.py/releases). Choose your
operating system and CPU architecture; these include Python and all runtime
dependencies. On Linux/macOS, make the downloaded file executable with
`chmod +x roci-*`. Run it in your site directory, for example
`./roci-linux-x64 build` or `roci-windows-x64.exe build`. Your site's content,
configuration, and themes remain separate from the executable.

Installing from source requires **Python 3.9+**. Install dependencies locally from `requirements.txt`:

```bash
pip install -r requirements.txt
# or install in editable mode
pip install -e .
```

### Dependencies

- `Jinja2` (>= 3.1) — Template rendering engine
- `markdown-it-py` (>= 3.0) — CommonMark parser
- `Pygments` (>= 2.14) — Code syntax highlighting
- `PyYAML` (>= 6.0) — YAML front-matter and configuration parsing

---

## Project Structure

A typical Rocinante project uses the following layout:

```text
.
├── site.yml                 # Global site configuration
├── content/                 # Site content (Markdown files)
│   ├── index.md             # Optional home page override
│   ├── about.md             # Page rendered at /about/
│   └── posts/               # Blog posts
│       ├── 2026-10-15-hello-world.md
│       └── 2026-10-19-bundled-post/
│           ├── index.md     # Post entry point
│           └── diagram.png  # Companion asset (copied alongside)
├── static/                  # Files copied verbatim to output root (e.g. favicon, robots.txt)
├── data/                    # Data files exposed as site.data.<file>
│   └── team.yml
├── templates/               # Site-level template overrides
│   └── custom.html
├── themes/                  # Theme directory
│   └── expanse/
│       ├── theme.yml        # Theme configuration defaults
│       ├── templates/       # Theme Jinja2 templates (index.html, post.html, page.html, etc.)
│       ├── assets/          # CSS, JS, fonts
│       └── data/            # Theme data files
└── _site/                   # Generated static output (default)
```

---

## Configuration (`site.yml`)

The site is configured via `site.yml` in the project root (see `site.example.yml` for an example). Defaults are layered in the following order: `DEFAULT_CONFIG` &rarr; `theme.yml` &rarr; `site.yml` &rarr; CLI arguments.

### Example `site.yml`

```yaml
title: "The Rocinante Log"
tagline: "Legitimate salvage in the belt"
description: "Dispatches and logs from the crew."
url: "https://example.com"
base_path: ""                     # Sub-path if hosted in a folder (e.g. /blog)
language: "en"
timezone: "UTC"
theme: "expanse"

# Directory names
content_dir: "content"
posts_dir: "posts"
static_dir: "static"
data_dir: "data"
templates_dir: "templates"
output_dir: "_site"

# Permalinks
permalinks:
  post: "/posts/{year}/{month}/{slug}/"
  page: "/{path}/"

# Pagination
pagination:
  per_page: 8
  path: "/page/{n}/"

# Reading & Syntax Highlighting
words_per_minute: 230
summary_length: 280
excerpt_separator: "<!--more-->"
highlight_style: "github-dark"     # Pygments style, or "none"

# Taxonomies
taxonomies:
  tags:
    label: "Tags"
    path: "/tags/"

# Machine-readable feeds
feed:
  path: "/feed.xml"
  limit: 20
  full_content: true

sitemap: true

search:
  path: "/search.json"
  text_length: 4000

author:
  name: "James Holden"
  email: "holden@rocinante.ship"

nav:
  - title: "Home"
    url: "/"
  - title: "About"
    url: "/about/"
  - title: "Archive"
    url: "/archive/"

# Deployment targets
deploy:
  default: ["production"]
  targets:
    production:
      command: "rsync -avz --delete {output}/ user@server:/var/www/site/"
      description: "Deploy to production server"
```

---

## Content & Writing

### Front Matter

Every Markdown file in `content/` can include YAML front matter enclosed by `---`:

```markdown
---
title: "First Contact"
date: 2026-10-19 14:30:00
tags:
  - space
  - exploration
layout: post             # Template to render (default: post or page)
draft: false             # Set to true to hide from regular builds
unlisted: false          # Exclude from post listings and feeds, but render page
permalink: /special/url/ # Explicit URL override
redirect_from:           # Redirect aliases
  - /old-first-contact/
summary: "A short custom summary for listings and feeds."
jinja: false             # Set to true to process Jinja2 tags inside the markdown body
---

This is the post content. Markdown formatting works out of the box.

<!--more-->

Content after the excerpt separator is only visible on the full post page.
```

### GitHub-Style Alerts

Use blockquotes with `[!NOTE]`, `[!TIP]`, `[!IMPORTANT]`, `[!WARNING]`, or `[!CAUTION]`:

```markdown
> [!NOTE]
> This is a helpful tip or note callout.
```

### Code Blocks with Captions & Highlighting

```markdown
```python:app.py
def main():
    print("Hello from Rocinante!")
```
```

---

## Templates & Jinja2

Templates have access to site context, helper functions, and custom filters.

### Context Globals

- `site`: Global state containing `site.posts`, `site.all_posts`, `site.pages`, `site.taxonomies`, `site.data`, `site.config`, and site metadata (`site.title`, `site.url`, etc.).
- `page`: Current document metadata and rendered fields (`page.title`, `page.content`, `page.date`, `page.toc`, `page.reading_time`, `page.words`, `page.tags`, `page.older`, `page.newer`).
- `url_for(path)`: Formats root-relative paths with `base_path` applied.
- `abs_url(path)`: Formats fully qualified absolute URLs including `url` and `base_path`.
- `asset_url(path)`: Generates asset paths appended with SHA-1 content hashes for cache-busting (e.g. `/assets/css/style.css?v=a1b2c3d4e5`).
- `now()`: Timezone-aware current timestamp.
- `stardate([dt])`: Calculates a Star Trek TNG-style stardate relative to year 2323.

### Custom Filters

- `date(format="%Y-%m-%d")`: Format date objects.
- `isodate`: Format date as ISO 8601 string.
- `stardate`: Format date as a stardate value.
- `slugify`: Generate URL-safe slug strings.
- `excerpt(length)`: Truncate text cleanly to a maximum length on word boundaries.
- `striphtml`: Strip HTML tags and UI elements to clean plain text.
- `pick(key)`: Deterministically pick an element from a sequence based on a key hash.

---

## CLI Usage

Run `python3 roci.py <command> [options]`.

### Commands

#### 1. `build`
Renders the static site to the configured output directory (`_site` by default).

```bash
python3 roci.py build [options]
```

- `--drafts`: Include posts marked as `draft: true`.
- `--future`: Include posts with publication dates in the future.
- `--url <url>`: Override the site base URL.
- `--base-path <path>`: Override the base path (e.g. `/blog`).
- `--output <dir>`: Override output directory.
- `-q, --quiet`: Suppress build summary output.

#### 2. `serve`
Starts a local development server with file watching and automatic live-reloading.

```bash
python3 roci.py serve [options]
```

- `--host <host>`: Host to bind (default: `127.0.0.1`).
- `--port <port>`: Port to bind (default: `4000`).
- `--drafts`: Preview draft posts during local editing.
- `--future`: Preview future-dated posts.
- `--no-reload`: Disable the automatic live-reload injection script.
- `-v, --verbose`: Enable request access logging.

#### 3. `new`
Scaffolds a new post or page with pre-populated front matter.

```bash
# Create a new draft post
python3 roci.py new post "My New Post" --tags "tech, python"

# Create a published post bundle (folder with index.md)
python3 roci.py new post "Photo Gallery" --bundle --publish

# Create a standalone page at content/projects/roci.md
python3 roci.py new page "Roci Project" --path projects/roci
```

#### 4. `check`
Builds the site and audits all HTML output for broken internal links and missing assets.

```bash
python3 roci.py check
```

#### 5. `deploy`
Builds and runs configured deployment commands defined in `site.yml`.

```bash
# Run default deployment target(s)
python3 roci.py deploy

# Deploy to specific targets
python3 roci.py deploy staging production

# Preview commands without executing
python3 roci.py deploy --dry-run

# Deploy to all defined targets
python3 roci.py deploy --all
```

#### 6. `clean`
Removes generated build output (`_site/`) and temporary build caches (`.roci/`).

```bash
python3 roci.py clean
```

---

## License

`roci.py` is [MIT Licensed](LICENSE). For third-party software components and license notices, see [NOTICE.md](NOTICE.md).
