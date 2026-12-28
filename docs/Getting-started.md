# Getting started

Use Python 3.9 or later. Run these commands from a checkout of this repository:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
cp site.example.yml site.yml
```

On Windows, activate the environment with `.venv\Scripts\activate` instead.
The dependencies are Jinja2, markdown-it-py, Pygments, and PyYAML.
You can also install Rocinante as a package via `pip install roci-py` (or `pip install -e .` from source) to get the `roci` command-line executable directly, or invoke `python roci.py`.

Edit `site.yml` to set your title, author, public `url`, and navigation. The
example's deployment destinations are placeholders; replace them before deploying.
The included themes are `expanse` (the default), `paper`, and `terminal`.

The main directories have distinct jobs:

```text
site.yml             Site identity, URLs, navigation, and build settings
content/posts/       Blog posts and post bundles
content/about.md     A standalone page at /about/
static/              Shared files copied to the output root
data/                YAML or JSON used by templates
templates/           Your overrides of selected theme templates
themes/              Installed themes, including their assets and defaults
_site/               Generated production website
```

Create `static/`, `data/`, or `templates/` when you need them. Only the content
directory and selected theme directory must already exist to build a basic site.
Edit files under `content/` and the source directories; edits to generated HTML
are replaced on the next build.

Create a post and preview it:

```bash
python roci.py new post "Hello world" --tags "news, python"
python roci.py serve --drafts
```

Open <http://127.0.0.1:4000/>. The new file is under `content/posts/`, named
with today's date and the title slug. Edit its Markdown body and save to rebuild
and reload the browser. Stop the server with Ctrl+C.

New posts start with `draft: true`. To publish, set `draft: false` and ensure the
publication date is not in the future, then build:

```bash
python roci.py build
```

Upload the contents of `_site/` to a static web host. A build replaces the output
directory, so keep your source files elsewhere.

The example navigation refers to `/about/`, but no About page is supplied.
Create it with `python roci.py new page "About"`, or remove that navigation item.
The bundled themes also reference `/favicon.ico` and `/img/social-card.png`;
provide `static/favicon.ico` and `static/img/social-card.png`, or override the
relevant template references before running the link checker.
Expanse additionally references `static/img/favicon-32.png`,
`static/apple-touch-icon.png`, `static/img/avatar-128.png`, and
`static/img/avatar-640.png`. Supply these assets or customize its templates.

Continue with [Using roci.py](Using-roci.md) and
[Writing posts and pages](Writing-posts-and-pages.md).
