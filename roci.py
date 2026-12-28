#!/usr/bin/env python3
"""
Rocinante — a small, fast, Jekyll-ish static site generator.

    "She's a legitimate salvage."

Input content is a hive of Markdown files under content/:

    content/posts/**.md        blog posts (YYYY-MM-DD-slug.md, or a folder with index.md for bundles)
    content/**.md              pages; the URL mirrors the path (content/uses.md -> /uses/)
    content/**/<other files>   copied alongside (such as images within a post, reference relatively)
    static/                    copied verbatim to the site root
    data/*.yml|json            raw data exposed to templates as site.data.<name>
    themes/<theme>/            templates/, assets/, data/, theme.yml
    templates/                 per-site overrides of theme templates
    site.yml                   configuration

Available commands:  build · serve · new · check · deploy · clean   (roci.py <cmd> --help)
"""
from __future__ import annotations

import argparse
import copy
import datetime as dt
import fnmatch
import hashlib
import html
import http.server
import json
import math
import os
import re
import shutil
import subprocess
import sys
import threading
import time
import unicodedata
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any
from urllib.parse import unquote, urlsplit
from xml.sax.saxutils import escape as xml_escape, quoteattr
from zoneinfo import ZoneInfo

# Attempt imports of external dependencies - fail early with clear guidance if anything is missing
try:
    import jinja2
    import yaml
    from markdown_it import MarkdownIt
    from pygments import highlight
    from pygments.formatters import HtmlFormatter
    from pygments.lexers import get_lexer_by_name
    from pygments.util import ClassNotFound
except ImportError as exc:  # pragma: no cover
    sys.exit(f"roci: missing dependency '{exc.name}'. Run: pip install -r requirements.txt")

__version__ = "1.0.0"

# Default baseline configuration options
DEFAULT_CONFIG: dict[str, Any] = {
    "title": "Untitled Site",
    "tagline": "",
    "description": "",
    "url": "http://localhost:4000",
    "base_path": "",
    "language": "en",
    "timezone": "UTC",
    "theme": "expanse",
    "content_dir": "content",
    "posts_dir": "posts",
    "static_dir": "static",
    "data_dir": "data",
    "templates_dir": "templates",
    "output_dir": "_site",
    "exclude": [],
    "permalinks": {
        "post": "/posts/{year}/{month}/{slug}/",
        "page": "/{path}/",
    },
    "pagination": {"per_page": 8, "path": "/page/{n}/"},
    "words_per_minute": 230,
    "summary_length": 280,
    "excerpt_separator": "<!--more-->",
    "highlight_style": "github-dark",
    "taxonomies": {"tags": {"label": "Tags", "path": "/tags/"}},
    # url -> template; rendered only if the theme provides the template.
    "special_pages": {
        "/archive/": "archive.html",
        "/search/": "search.html",
        "/404.html": "404.html",
    },
    "alerts": {
        "note": "Note",
        "tip": "Tip",
        "important": "Important",
        "warning": "Warning",
        "caution": "Caution",
    },
    "feed": {"path": "/feed.xml", "limit": 20, "full_content": True},
    "sitemap": True,
    "search": {"path": "/search.json", "text_length": 4000},
    "author": {"name": "", "email": ""},
    "nav": [],
    "deploy": {"default": [], "targets": {}},
}


class BuildError(Exception):
    """Raised when site building or validation fails due to user configuration or content errors."""
    pass


# ───────────────────────────────────────────────────────────── UTILITY FUNCTIONS


def deep_merge(base: dict, extra: dict) -> dict:
    """Recursively merges dictionary `extra` into `base` without mutating inputs.
    
    Nested dictionaries are merged recursively, while all other scalar or collection
    values in `extra` overwrite matching keys in `base`.
    """
    out = dict(base)
    for key, value in (extra or {}).items():
        if isinstance(value, dict) and isinstance(out.get(key), dict):
            out[key] = deep_merge(out[key], value)
        else:
            out[key] = value
    return out


def slugify(text: str) -> str:
    """Transforms arbitrary strings into URL-safe, lowercase hyphenated slugs."""
    text = unicodedata.normalize("NFKD", str(text)).encode("ascii", "ignore").decode()
    text = re.sub(r"[^\w\s-]", "", text.lower())
    return re.sub(r"[\s_-]+", "-", text).strip("-")


def strip_tags(markup: str) -> str:
    """Strips HTML tags and UI additions (anchors, code headers) to yield clean plain text."""
    markup = re.sub(r"<(script|style)\b.*?</\1>", " ", markup, flags=re.S | re.I)
    # Drop UI chrome the Markdown renderer adds: heading "#" anchors and code-block captions.
    markup = re.sub(r'<a class="heading-anchor"[^>]*>.*?</a>|<figcaption class="code-head">.*?</figcaption>',
                    " ",
                    markup,
                    flags=re.S)
    text = html.unescape(re.sub(r"<[^>]+>", " ", markup))
    return re.sub(r"\s+", " ", text).strip()


def truncate_words(text: str, length: int) -> str:
    """Truncates text to a maximum character length without breaking words mid-way."""
    if len(text) <= length:
        return text
    cut = text[:length].rsplit(" ", 1)[0].rstrip(",.;:—-")
    return cut + "…"


def as_list(value: Any) -> list[str]:
    """Coerces front-matter values into a list of non-empty strings.
    
    Supports native YAML lists/tuples, comma-delimited strings, or space-delimited Jekyll-style strings.
    """
    if value is None:
        return []
    if isinstance(value, (list, tuple)):
        return [str(v).strip() for v in value if str(v).strip()]
    value = str(value)
    parts = value.split(",") if "," in value else value.split()
    return [p.strip() for p in parts if p.strip()]


def coerce_datetime(value: Any, tz: dt.tzinfo) -> dt.datetime:
    """Parses various date/time representations into a timezone-aware datetime instance."""
    if isinstance(value, dt.datetime):
        d = value
    elif isinstance(value, dt.date):
        d = dt.datetime(value.year, value.month, value.day)
    elif isinstance(value, str):
        d = dt.datetime.fromisoformat(value.strip().replace("Z", "+00:00"))
    else:
        raise ValueError(f"can't read {value!r} as a date")
    return d.replace(tzinfo=tz) if d.tzinfo is None else d.astimezone(tz)


def stardate(when: dt.datetime | None = None) -> float:
    """Calculates a TNG-style stardate relative to year 2323."""
    when = when or dt.datetime.now(dt.timezone.utc)
    year_start = dt.datetime(when.year, 1, 1, tzinfo=when.tzinfo)
    days = 366 if when.year % 4 == 0 and (when.year % 100 != 0 or when.year % 400 == 0) else 365
    frac = (when - year_start).total_seconds() / (days * 86400)
    return round(1000 * (when.year - 2323) + 1000 * frac, 2)


def url_to_relpath(url: str) -> Path:
    """Maps a site URL path to its relative filesystem output path.
    
    Directory-style URLs (ending with `/` or without file extensions) map to `index.html` subfiles.
    """
    path = url.lstrip("/")
    if not path or path.endswith("/") or not Path(path).suffix:
        return Path(path) / "index.html"
    return Path(path)


def normalize_url(url: str) -> str:
    """Normalizes URL paths to start with `/`, remove duplicate slashes, and ensure trailing slashes for non-files."""
    url = "/" + re.sub(r"/{2,}", "/", url.strip().lstrip("/"))
    if not Path(url).suffix and not url.endswith("/"):
        url += "/"
    return url


class Color:
    """Terminal ANSI color helper, automatically disabled if stdout is not a TTY or NO_COLOR is set."""
    on = sys.stdout.isatty() and os.environ.get("NO_COLOR") is None

    @classmethod
    def wrap(cls, code: str, text: str) -> str:
        """Wraps text with ANSI escape sequence codes if terminal color output is active."""
        return f"\033[{code}m{text}\033[0m" if cls.on else text


def info(msg: str) -> None:
    """Logs an informational message to stdout prefixed with a colored indicator."""
    print(Color.wrap("36", "▸ ") + msg, flush=True)


def warn(msg: str) -> None:
    """Logs a warning message to stderr prefixed with a colored warning symbol."""
    print(Color.wrap("33", "⚠ ") + msg, file=sys.stderr)


# ──────────────────────────────────────────────────────────────── CONFIG STUFF


def load_config(root: Path, config_file: str = "site.yml", overrides: dict | None = None) -> dict:
    """Loads and merges configuration hierarchy: DEFAULT_CONFIG -> theme.yml -> site.yml -> CLI overrides.
    
    Ensures URL formatting and base_path prefixes are normalized for downstream template and path generation.
    """
    path = root / config_file
    if not path.exists():
        raise BuildError(f"no {config_file} in {root} — is this a Rocinante site?")
    user = yaml.safe_load(path.read_text("utf-8")) or {}
    theme = user.get("theme", DEFAULT_CONFIG["theme"])
    theme_file = root / "themes" / theme / "theme.yml"
    theme_cfg = yaml.safe_load(theme_file.read_text("utf-8")) or {} if theme_file.exists() else {}
    cfg = deep_merge(deep_merge(copy.deepcopy(DEFAULT_CONFIG), theme_cfg), user)
    cfg = deep_merge(cfg, {k: v for k, v in (overrides or {}).items() if v is not None})
    cfg["url"] = str(cfg["url"]).rstrip("/")
    base = str(cfg.get("base_path") or "").strip("/")
    cfg["base_path"] = f"/{base}" if base else ""
    return cfg


# ───────────────────────────────────────────────────────────── DOCUMENTS AND DATACLASSES


# Regular expressions for front-matter delimiters and filename date prefixes.
FRONT_MATTER_RE = re.compile(r"\A---[ \t]*\r?\n(.*?)^(?:---|\.\.\.)[ \t]*\r?$\n?", re.S | re.M)
DATE_PREFIX_RE = re.compile(r"^(\d{4}-\d{2}-\d{2})-(.+)$")


@dataclass(eq=False)
class Term:
    """A single term within a taxonomy (e.g. tag 'python' in taxonomy 'tags')."""
    taxonomy: str
    name: str
    slug: str
    url: str
    posts: list["Document"] = field(default_factory=list)

    @property
    def count(self) -> int:
        """Returns the number of published posts associated with this term."""
        return len(self.posts)


@dataclass(eq=False)
class Taxonomy:
    """A taxonomy category (e.g., tags, categories) containing keyed terms."""
    key: str
    label: str
    url: str
    terms: dict[str, Term] = field(default_factory=dict)

    @property
    def by_count(self) -> list[Term]:
        """Returns terms ordered by frequency descending, then alphabetically by name."""
        return sorted(self.terms.values(), key=lambda t: (-t.count, t.name.lower()))

    @property
    def by_name(self) -> list[Term]:
        """Returns terms ordered alphabetically by name."""
        return sorted(self.terms.values(), key=lambda t: t.name.lower())


@dataclass(eq=False)
class Document:
    """Represents a parsed Markdown source file (post or standalone page)."""
    source: Path
    rel: Path
    kind: str  # "post" | "page"
    meta: dict
    body: str
    title: str = ""
    slug: str = ""
    date: dt.datetime | None = None
    updated: dt.datetime | None = None
    url: str = ""
    layout: str = ""
    draft: bool = False
    unlisted: bool = False
    content: str = ""
    excerpt: str = ""
    summary: str = ""
    toc: list[dict] = field(default_factory=list)
    words: int = 0
    reading_time: int = 0
    terms: dict[str, list[Term]] = field(default_factory=dict)
    bundle: Path | None = None
    older: "Document | None" = None
    newer: "Document | None" = None

    def __getattr__(self, name: str) -> Any:
        # Fall back to front-matter metadata dictionary for direct property access in templates.
        meta = self.__dict__.get("meta") or {}
        if name in meta:
            return meta[name]
        raise AttributeError(name)

    @property
    def year(self) -> int | None:
        """Convenience property returning the publication year."""
        return self.date.year if self.date else None

    @property
    def tags(self) -> list[Term]:
        """Convenience property returning all associated tag terms."""
        return self.terms.get("tags", [])

    def __repr__(self) -> str:
        return f"<Document {self.rel}>"


# ────────────────────────────────────────────────────────────── SHAKA, WHEN THE MARKDOWN FELL


# Matches GitHub-style alert callouts in blockquotes (e.g., [!NOTE], [!WARNING]).
ALERT_RE = re.compile(r"<blockquote>\s*<p>\[!(NOTE|TIP|IMPORTANT|WARNING|CAUTION)\][ \t]*\n?", re.I)


class Markdown:
    """Markdown renderer using markdown-it-py and Pygments syntax highlighting.
    
    Provides heading IDs, Table of Contents extraction, GitHub-style alert callouts,
    lazy-loaded images, external link attributes, and base_path url rewriting.
    """

    def __init__(self, cfg: dict):
        self.cfg = cfg
        self.base_path = cfg["base_path"]
        self.site_host = urlsplit(cfg["url"]).netloc
        self.formatter = HtmlFormatter(cssclass="highlight", wrapcode=True)
        md = MarkdownIt("commonmark", {"html": True, "typographer": True})
        md.enable(["table", "strikethrough", "replacements", "smartquotes"])
        md.core.ruler.push("roci_heading_ids", self._heading_ids)
        self.md = md

        this = self
        default_image = md.renderer.rules["image"]

        # Custom rendering rule for fenced code blocks with language and optional file captions.
        def fence(r, tokens, idx, options, env):
            tok = tokens[idx]
            lang, _, rest = tok.info.strip().partition(" ")
            filename = ""
            if ":" in lang:
                lang, filename = lang.split(":", 1)
            if m := re.search(r'title="([^"]*)"', rest):
                filename = m.group(1)
            return this.code_block(tok.content, lang, filename)

        # Standard indented code block handler.
        def code_block(r, tokens, idx, options, env):
            return this.code_block(tokens[idx].content, "", "")

        # Heading close rule injecting a permanent clickable anchor link.
        def heading_close(r, tokens, idx, options, env):
            anchor = tokens[idx - 2].attrGet("id") if idx >= 2 else None
            link = f'<a class="heading-anchor" href="#{anchor}" aria-label="Link to this section">#</a>' if anchor else ""
            return f"{link}</{tokens[idx].tag}>\n"

        # Link rule rewriting root-relative links and adding noopener/external class to off-site links.
        def link_open(r, tokens, idx, options, env):
            tok = tokens[idx]
            href = str(tok.attrGet("href") or "")
            tok.attrSet("href", this.rewrite_url(href))
            netloc = urlsplit(href).netloc
            if netloc and netloc != this.site_host:
                tok.attrSet("rel", "noopener")
                tok.attrJoin("class", "external")
            return r.renderToken(tokens, idx, options, env)

        # Image rule rewriting paths and setting loading=lazy for performance optimization.
        def image(r, tokens, idx, options, env):
            tok = tokens[idx]
            tok.attrSet("src", this.rewrite_url(str(tok.attrGet("src") or "")))
            tok.attrSet("loading", "lazy")
            tok.attrSet("decoding", "async")
            return default_image(tokens, idx, options, env)

        # Table wrapper rules for responsive horizontal scrolling.
        def table_open(r, tokens, idx, options, env):
            return '<div class="table-wrap">' + r.renderToken(tokens, idx, options, env)

        def table_close(r, tokens, idx, options, env):
            return r.renderToken(tokens, idx, options, env) + "</div>\n"

        for name, fn in {
            "fence": fence, "code_block": code_block, "heading_close": heading_close,
            "link_open": link_open, "image": image, "table_open": table_open, "table_close": table_close,
        }.items():
            md.add_render_rule(name, fn)

    def rewrite_url(self, url: str) -> str:
        """Prefixes root-relative URLs with configured base_path if applicable."""
        if self.base_path and url.startswith("/") and not url.startswith("//"):
            return self.base_path + url
        return url

    def code_block(self, code: str, lang: str, filename: str) -> str:
        """Formats code with Pygments syntax highlighting or standard HTML escaping if lexer is unknown."""
        try:
            lexer = get_lexer_by_name(lang) if lang else None
        except ClassNotFound:
            lexer = None
        if lexer:
            body = highlight(code, lexer, self.formatter)
        else:
            body = f'<div class="highlight"><pre><code>{html.escape(code)}</code></pre></div>'
        label = html.escape(lang or "text")
        head = f'<span class="code-lang">{label}</span>'
        if filename:
            head += f'<span class="code-file">{html.escape(filename)}</span>'
        return f'<figure class="code-block" data-lang="{label}"><figcaption class="code-head">{head}</figcaption>{body}</figure>\n'

    @staticmethod
    def _heading_ids(state) -> None:
        """Core parser rule assigning unique slugified anchor IDs to headings and compiling the TOC entries."""
        seen: dict[str, int] = state.env.setdefault("_ids", {})
        toc: list[dict] = state.env.setdefault("toc", [])
        tokens = state.tokens
        for i, tok in enumerate(tokens):
            if tok.type != "heading_open":
                continue
            children = tokens[i + 1].children or []
            text = "".join(c.content for c in children if c.type in ("text", "code_inline"))
            base = str(tok.attrGet("id") or slugify(text) or "section")
            if base in seen:
                seen[base] += 1
                slug = f"{base}-{seen[base]}"
            else:
                seen[base] = 0
                slug = base
            tok.attrSet("id", slug)
            toc.append({"level": int(tok.tag[1]), "id": slug, "text": text})

    def render(self, text: str) -> tuple[str, list[dict]]:
        """Renders Markdown text to HTML and extracts table of contents items."""
        env: dict = {}
        out = self.md.render(text, env)
        alerts = self.cfg["alerts"]

        def alert(m: re.Match) -> str:
            kind = m.group(1).lower()
            label = html.escape(str(alerts.get(kind, kind.title())))
            return f'<blockquote class="alert alert-{kind}"><p class="alert-title">{label}</p><p>'

        out = ALERT_RE.sub(alert, out).replace("<p></p>", "")
        return out, env.get("toc", [])

    def stylesheet(self) -> str:
        """Generates Pygments CSS rules according to the active highlight_style."""
        style = self.cfg.get("highlight_style")
        if not style or style == "none":
            return ""
        return HtmlFormatter(style=style).get_style_defs(".highlight")


# ───────────────────────────────────────────────────────────────── SITE STUFF


class Site:
    """Global site state context object exposed to Jinja2 templates via `site`.
    
    Provides access to posts, pages, taxonomies, data files, build metadata, and configuration.
    """

    def __init__(self, cfg: dict, dev: bool):
        self.config = cfg
        self.dev = dev
        self.posts: list[Document] = []  # listed posts, newest first
        self.all_posts: list[Document] = []  # including unlisted
        self.pages: list[Document] = []
        self.taxonomies: dict[str, Taxonomy] = {}
        self.data: dict[str, Any] = {}
        self.build_time = dt.datetime.now(ZoneInfo(cfg["timezone"]))
        self.version = __version__

    def __getattr__(self, name: str) -> Any:
        try:
            return self.__dict__["config"][name]
        except KeyError:
            raise AttributeError(name) from None


@dataclass
class BuildStats:
    """Metrics tracking generation output counts and execution time."""
    posts: int = 0
    pages: int = 0
    files: int = 0
    seconds: float = 0.0


class Builder:
    """Handles asset compilation, document parsing, template rendering, and file output writing."""

    def __init__(self, root: Path, cfg: dict, *, drafts: bool = False, future: bool = False,
                 dev: bool = False, output: Path | None = None):
        self.root = root.resolve()
        self.cfg = cfg
        self.drafts = drafts
        self.future = future
        self.dev = dev
        self.tz = ZoneInfo(cfg["timezone"])
        self.content_dir = self.root / cfg["content_dir"]
        self.posts_dir = self.content_dir / cfg["posts_dir"]
        self.static_dir = self.root / cfg["static_dir"]
        self.data_dir = self.root / cfg["data_dir"]
        self.theme_dir = self.root / "themes" / cfg["theme"]
        self.site_templates = self.root / cfg["templates_dir"]
        self.output = (output or self.root / cfg["output_dir"]).resolve()
        self.out = self.output  # where files are written; points at a staging dir mid-build
        self.md = Markdown(cfg)
        self.site = Site(cfg, dev)
        self._asset_hashes: dict[str, str] = {}
        self._written: dict[Path, str] = {}
        self._sitemap: list[tuple[str, dt.datetime | None]] = []
        self._check_paths()
        self.env = self._jinja_env()

    # ── setup ──

    def _check_paths(self) -> None:
        """Validates that necessary directories exist and output directory does not conflict with source paths."""
        if not self.theme_dir.is_dir():
            raise BuildError(f"theme '{self.cfg['theme']}' not found at {self.theme_dir}")
        guarded = [self.root, self.content_dir, self.static_dir, self.theme_dir, self.data_dir]
        for g in guarded:
            if self.output == g or self.output in g.parents:
                raise BuildError(f"output_dir {self.output} would clobber {g}; pick another")

    def _jinja_env(self) -> jinja2.Environment:
        """Initializes the Jinja2 template rendering environment with custom loaders, filters, and global functions."""
        loaders = [jinja2.FileSystemLoader(str(p)) for p in (self.site_templates, self.theme_dir / "templates") if p.is_dir()]
        env = jinja2.Environment(
            loader=jinja2.ChoiceLoader(loaders),
            autoescape=jinja2.select_autoescape(["html", "xml"]),
            trim_blocks=True,
            lstrip_blocks=True,
            undefined=jinja2.ChainableUndefined,
            extensions=["jinja2.ext.do", "jinja2.ext.loopcontrols"],
        )
        env.globals.update(
            site=self.site, url_for=self.url_for, abs_url=self.abs_url, asset_url=self.asset_url,
            now=lambda: dt.datetime.now(self.tz), stardate=stardate,
        )
        env.filters.update(
            date=lambda d, fmt="%Y-%m-%d": d.strftime(fmt) if d else "",
            isodate=lambda d: d.isoformat() if d else "",
            stardate=lambda d: f"{stardate(d):.2f}",
            slugify=slugify, url_for=self.url_for, abs_url=self.abs_url,
            excerpt=truncate_words, striphtml=strip_tags,
            pick=lambda seq, key: seq[int(hashlib.md5(str(key).encode()).hexdigest(), 16) % len(seq)] if seq else None,
        )
        return env

    # ── url helpers (document URLs never include base_path; these add it) ──

    def url_for(self, path: str = "/") -> str:
        """Generates a site-relative URL with base_path applied."""
        path = str(path)
        if re.match(r"^[a-z][a-z0-9+.-]*:|^//|^#", path):
            return path
        return self.cfg["base_path"] + "/" + path.lstrip("/")

    def abs_url(self, path: str = "/") -> str:
        """Generates an absolute URL including site domain and base_path."""
        path = self.url_for(path)
        return path if re.match(r"^[a-z][a-z0-9+.-]*:|^//", path) else self.cfg["url"] + path

    def asset_url(self, path: str) -> str:
        """Returns an asset URL appended with a SHA-1 content hash query parameter for cache busting."""
        rel = path.lstrip("/")
        if rel not in self._asset_hashes:
            f = self.out / rel
            self._asset_hashes[rel] = hashlib.sha1(f.read_bytes()).hexdigest()[:10] if f.is_file() else ""
        h = self._asset_hashes[rel]
        return self.url_for(rel) + (f"?v={h}" if h else "")

    # ── build ──

    def build(self) -> BuildStats:
        """Executes a full atomic site build into a temporary directory and swaps it upon successful completion."""
        start = time.perf_counter()
        self.out = self.output.with_name(self.output.name + ".building")
        if self.out.exists():
            shutil.rmtree(self.out)
        self.out.mkdir(parents=True)
        try:
            self._copy_tree(self.theme_dir / "assets", self.out / "assets", ignore_hidden=True)
            self._copy_tree(self.static_dir, self.out, ignore_hidden=False)
            if css := self.md.stylesheet():
                (self.out / "assets" / "css").mkdir(parents=True, exist_ok=True)
                (self.out / "assets" / "css" / "highlight.css").write_text(css, "utf-8")
            self._load_data()
            self._load_documents()
            self._link_documents()
            self._render_all()
            self._write_feed()
            self._write_sitemap()
            self._write_search_index()
        except Exception:
            shutil.rmtree(self.out, ignore_errors=True)
            raise
        self._swap_output()
        return BuildStats(
            posts=len(self.site.all_posts), pages=len(self.site.pages),
            files=sum(1 for p in self.output.rglob("*") if p.is_file()),
            seconds=time.perf_counter() - start,
        )

    def _swap_output(self) -> None:
        """Atomically replaces the existing output directory with the completed staging directory."""
        old = self.output.with_name(self.output.name + ".old")
        if old.exists():
            shutil.rmtree(old)
        if self.output.exists():
            self.output.rename(old)
        self.out.rename(self.output)
        shutil.rmtree(old, ignore_errors=True)
        self.out = self.output

    def _excluded(self, rel: Path) -> bool:
        """Checks if a path matches any pattern in the configured exclude list."""
        return any(fnmatch.fnmatch(rel.as_posix(), pat) for pat in self.cfg.get("exclude") or [])

    def _copy_tree(self, src: Path, dst: Path, ignore_hidden: bool) -> None:
        """Recursively copies files from source to destination directory, ignoring OS artifacts and excluded files."""
        if not src.is_dir():
            return
        for path in sorted(src.rglob("*")):
            rel = path.relative_to(src)
            if not path.is_file() or path.name in (".DS_Store", "Thumbs.db") or self._excluded(rel):
                continue
            if ignore_hidden and any(part.startswith(".") for part in rel.parts):
                continue
            target = dst / rel
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(path, target)

    def _load_data(self) -> None:
        """Loads data dictionaries from YAML and JSON files located in theme and site data directories."""
        for base in (self.theme_dir / "data", self.data_dir):
            if not base.is_dir():
                continue
            for path in sorted(base.iterdir()):
                if path.suffix in (".yml", ".yaml"):
                    self.site.data[path.stem] = yaml.safe_load(path.read_text("utf-8"))
                elif path.suffix == ".json":
                    self.site.data[path.stem] = json.loads(path.read_text("utf-8"))

    # ── documents ──

    def _load_documents(self) -> None:
        """Discovers, parses, and organizes posts, pages, and bundled companion assets in the content directory."""
        if not self.content_dir.is_dir():
            raise BuildError(f"content directory {self.content_dir} doesn't exist")
        now = dt.datetime.now(self.tz)
        bundles: dict[Path, Document] = {}
        loose_files: list[Path] = []

        for path in sorted(self.content_dir.rglob("*")):
            rel = path.relative_to(self.content_dir)
            if not path.is_file() or any(p.startswith((".", "_")) for p in rel.parts) or self._excluded(rel):
                continue
            if path.suffix.lower() not in (".md", ".markdown"):
                loose_files.append(path)
                continue
            doc = self._read_document(path, rel)
            if doc is None:
                continue
            if doc.kind == "post":
                if (doc.draft and not self.drafts) or (doc.date > now and not self.future):
                    continue
                self.site.all_posts.append(doc)
                if doc.bundle:
                    bundles[doc.bundle] = doc
            else:
                if doc.draft and not self.drafts:
                    continue
                self.site.pages.append(doc)

        # Non-markdown files: bundle assets follow their post; everything else mirrors its path.
        for path in loose_files:
            bundle_dir = next((p for p in path.parents if self.posts_dir in p.parents and (p / "index.md").is_file()), None)
            if bundle_dir is not None:
                owner = bundles.get(bundle_dir)
                if owner is None:
                    continue  # belongs to a draft/future post that isn't being built
                target = self.out / url_to_relpath(owner.url).parent / path.relative_to(bundle_dir)
            else:
                target = self.out / path.relative_to(self.content_dir)
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(path, target)

        self.site.all_posts.sort(key=lambda d: (d.date, d.title), reverse=True)
        self.site.posts = [p for p in self.site.all_posts if not p.unlisted]
        self.site.pages.sort(key=lambda d: (d.meta.get("weight", 0), d.title.lower()))

    def _read_document(self, path: Path, rel: Path) -> Document | None:
        """Parses front-matter metadata and calculates permalink, dates, and classification for a document."""
        text = path.read_text("utf-8").lstrip("﻿")
        meta: dict = {}
        if m := FRONT_MATTER_RE.match(text):
            try:
                meta = yaml.safe_load(m.group(1)) or {}
            except yaml.YAMLError as exc:
                raise BuildError(f"{rel}: bad front matter:\n{exc}") from None
            if not isinstance(meta, dict):
                raise BuildError(f"{rel}: front matter must be a mapping")
            text = text[m.end():]

        is_post = self.posts_dir in path.parents and not (path.name == "index.md" and path.parent == self.posts_dir)
        doc = Document(source=path, rel=rel, kind="post" if is_post else "page", meta=meta, body=text)
        doc.draft = bool(meta.get("draft", False)) or meta.get("published") is False
        doc.unlisted = bool(meta.get("unlisted", False))

        stem = path.parent.name if path.stem == "index" and is_post else path.stem
        if is_post and path.stem == "index":
            doc.bundle = path.parent
        date_str = None
        if m := DATE_PREFIX_RE.match(stem):
            date_str, stem = m.groups()
        try:
            if meta.get("date") is not None:
                doc.date = coerce_datetime(meta["date"], self.tz)
            elif date_str:
                doc.date = coerce_datetime(date_str, self.tz)
            elif is_post:
                doc.date = dt.datetime.fromtimestamp(path.stat().st_mtime, self.tz)
            if meta.get("updated") is not None:
                doc.updated = coerce_datetime(meta["updated"], self.tz)
        except ValueError as exc:
            raise BuildError(f"{rel}: {exc}") from None

        doc.slug = str(meta.get("slug") or slugify(stem))
        doc.title = str(meta.get("title") or stem.replace("-", " ").title())
        doc.layout = str(meta.get("layout") or doc.kind)

        if meta.get("permalink"):
            doc.url = normalize_url(str(meta["permalink"]))
        elif is_post:
            d = doc.date
            doc.url = normalize_url(self.cfg["permalinks"]["post"].format(
                year=f"{d.year:04d}", month=f"{d.month:02d}", day=f"{d.day:02d}", slug=doc.slug))
        else:
            page_path = rel.with_suffix("")
            if page_path.name == "index":
                page_path = page_path.parent
            p = "/".join(slugify(part) for part in page_path.parts)
            doc.url = normalize_url(self.cfg["permalinks"]["page"].format(path=p)) if p else "/"
        return doc

    def _render_markdown(self, doc: Document) -> None:
        """Renders document Markdown content, extracts excerpts, word count, reading time estimate, and summary."""
        body = doc.body
        if doc.meta.get("jinja"):
            body = self.env.from_string(body).render(page=doc)
        doc.content, doc.toc = self.md.render(body)
        sep = self.cfg.get("excerpt_separator")
        if sep and sep in body:
            doc.excerpt, _ = self.md.render(body.split(sep, 1)[0])
        elif m := re.search(r"<p>(.*?)</p>", doc.content, re.S):
            doc.excerpt = f"<p>{m.group(1)}</p>"
        text = strip_tags(doc.content)
        doc.words = len(re.findall(r"\w+", text))
        doc.reading_time = max(1, math.ceil(doc.words / int(self.cfg["words_per_minute"])))
        summary = doc.meta.get("summary") or doc.meta.get("description") or strip_tags(doc.excerpt)
        doc.summary = truncate_words(str(summary), int(self.cfg["summary_length"]))

    def _link_documents(self) -> None:
        """Processes content rendering, chronologically links adjacent posts, and builds taxonomy terms."""
        for doc in self.site.all_posts + self.site.pages:
            self._render_markdown(doc)

        listed = self.site.posts
        for i, post in enumerate(listed):
            post.newer = listed[i - 1] if i > 0 else None
            post.older = listed[i + 1] if i + 1 < len(listed) else None

        for key, tcfg in (self.cfg.get("taxonomies") or {}).items():
            tcfg = tcfg or {}
            tax = Taxonomy(key=key, label=str(tcfg.get("label", key.title())),
                           url=normalize_url(str(tcfg.get("path", f"/{key}/"))))
            for post in self.site.all_posts:
                post.terms[key] = []
                for name in as_list(post.meta.get(key)):
                    slug = slugify(name)
                    if not slug:
                        continue
                    term = tax.terms.get(slug)
                    if term is None:
                        term = tax.terms[slug] = Term(key, name, slug, normalize_url(f"{tax.url}{slug}/"))
                    post.terms[key].append(term)
                    if not post.unlisted:
                        term.posts.append(post)
            self.site.taxonomies[key] = tax

    # ── rendering ──

    def _write(self, url: str, content: str, sitemap: bool = True, lastmod: dt.datetime | None = None) -> None:
        """Writes rendered HTML/text content to its target file, adding livereload scripts during dev mode."""
        rel = url_to_relpath(url)
        target = self.out / rel
        if target in self._written:
            warn(f"{url} is generated twice ({self._written[target]}); the later one wins")
        self._written[target] = url
        if self.dev and rel.suffix == ".html":
            content = content.replace("</body>", LIVERELOAD_SNIPPET + "</body>", 1)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, "utf-8")
        if sitemap and rel.suffix == ".html":
            self._sitemap.append((url, lastmod))

    def _render(self, templates: list[str], url: str, **ctx: Any) -> str:
        """Renders the first matching template found from a candidate list."""
        try:
            tpl = self.env.select_template(templates)
            return tpl.render(url=url, **ctx)
        except jinja2.TemplateError as exc:
            where = f"{getattr(exc, 'filename', '') or ''}:{getattr(exc, 'lineno', '') or ''}"
            raise BuildError(f"template error rendering {url} ({where}): {exc}") from None

    def _has_template(self, name: str) -> bool:
        """Checks if a specified template exists within the active template loaders."""
        try:
            self.env.get_template(name)
            return True
        except jinja2.TemplateNotFound:
            return False

    def _render_all(self) -> None:
        """Renders documents, alias redirects, paginated index pages, taxonomy term listings, and special pages."""
        for doc in self.site.all_posts + self.site.pages:
            html_out = self._render([f"{doc.layout}.html", f"{doc.kind}.html", "page.html"], doc.url, page=doc)
            in_sitemap = not doc.unlisted and doc.meta.get("sitemap", True) is not False
            self._write(doc.url, html_out, sitemap=in_sitemap, lastmod=doc.updated or doc.date)
            for alias in as_list(doc.meta.get("redirect_from") or doc.meta.get("aliases")):
                self._write(normalize_url(alias), REDIRECT_TEMPLATE.format(
                    url=html.escape(self.abs_url(doc.url)), title=html.escape(doc.title)), sitemap=False)

        # Paginated home page — unless content/index.md claims "/".
        if not any(d.url == "/" for d in self.site.pages):
            per_page = max(1, int(self.cfg["pagination"]["per_page"]))
            chunks = [self.site.posts[i:i + per_page] for i in range(0, len(self.site.posts), per_page)] or [[]]
            page_url = lambda n: "/" if n == 1 else normalize_url(self.cfg["pagination"]["path"].format(n=n))
            for n, items in enumerate(chunks, start=1):
                paginator = {
                    "page": n, "total_pages": len(chunks), "posts": items,
                    "prev_url": page_url(n - 1) if n > 1 else None,
                    "next_url": page_url(n + 1) if n < len(chunks) else None,
                    "pages": [{"n": i, "url": page_url(i)} for i in range(1, len(chunks) + 1)],
                }
                self._write(page_url(n), self._render(["index.html"], page_url(n), paginator=paginator,
                                                      page={"title": None if n == 1 else f"Page {n}"}))

        for tax in self.site.taxonomies.values():
            if self._has_template("taxonomy.html"):
                self._write(tax.url, self._render(["taxonomy.html"], tax.url, taxonomy=tax, page={"title": tax.label}))
            for term in tax.terms.values():
                if not term.posts:
                    continue
                self._write(term.url, self._render(
                    [f"{tax.key}_term.html", "term.html"], term.url,
                    taxonomy=tax, term=term, page={"title": f"{tax.label}: {term.name}"}))

        for url, template in (self.cfg.get("special_pages") or {}).items():
            if template and self._has_template(template):
                url = normalize_url(url)
                self._write(url, self._render([template], url, page={"title": None}),
                            sitemap=not url.endswith("404.html"))

    # ── machine-readable outputs (feeds, sitemaps, etc.) ──

    def _write_feed(self) -> None:
        """Generates an Atom XML feed (feed.xml) for published posts."""
        fcfg = self.cfg.get("feed")
        if not fcfg:
            return
        posts = self.site.posts[: int(fcfg.get("limit", 20))]
        updated = max((p.updated or p.date for p in posts), default=self.site.build_time)
        author = self.cfg.get("author") or {}
        feed_url = self.abs_url(fcfg["path"])
        out = [
            '<?xml version="1.0" encoding="utf-8"?>',
            f'<feed xmlns="http://www.w3.org/2005/Atom" xml:lang={quoteattr(self.cfg["language"])}>',
            f"<title>{xml_escape(self.cfg['title'])}</title>",
            f"<subtitle>{xml_escape(self.cfg.get('tagline') or self.cfg.get('description') or '')}</subtitle>",
            f'<link href={quoteattr(feed_url)} rel="self" type="application/atom+xml"/>',
            f'<link href={quoteattr(self.abs_url("/"))} rel="alternate" type="text/html"/>',
            f"<id>{xml_escape(self.abs_url('/'))}</id>",
            f"<updated>{updated.isoformat()}</updated>",
            f'<generator uri="https://jonnyfunfun.ninja" version="{__version__}">Rocinante</generator>',
        ]
        if author.get("name"):
            out.append(f"<author><name>{xml_escape(author['name'])}</name></author>")
        for p in posts:
            link = self.abs_url(p.url)
            body = p.content if fcfg.get("full_content", True) else (p.excerpt or p.summary)
            out += [
                "<entry>",
                f"<title>{xml_escape(p.title)}</title>",
                f'<link href={quoteattr(link)} rel="alternate" type="text/html"/>',
                f"<id>{xml_escape(link)}</id>",
                f"<published>{p.date.isoformat()}</published>",
                f"<updated>{(p.updated or p.date).isoformat()}</updated>",
                *[f"<category term={quoteattr(t.name)}/>" for t in p.tags],
                f"<summary>{xml_escape(p.summary)}</summary>",
                f'<content type="html" xml:base={quoteattr(link)}>{xml_escape(body)}</content>',
                "</entry>",
            ]
        out.append("</feed>")
        self._write(fcfg["path"], "\n".join(out) + "\n", sitemap=False)

    def _write_sitemap(self) -> None:
        """Generates standard sitemap.xml and robots.txt referencing the sitemap."""
        if not self.cfg.get("sitemap"):
            return
        rows = []
        for url, lastmod in sorted(set(self._sitemap), key=lambda r: r[0]):
            mod = f"<lastmod>{lastmod.date().isoformat()}</lastmod>" if lastmod else ""
            rows.append(f"<url><loc>{xml_escape(self.abs_url(url))}</loc>{mod}</url>")
        self._write("/sitemap.xml", '<?xml version="1.0" encoding="utf-8"?>\n'
                    '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
                    + "\n".join(rows) + "\n</urlset>\n", sitemap=False)
        if not (self.out / "robots.txt").exists():
            self._write("/robots.txt", f"User-agent: *\nAllow: /\n\nSitemap: {self.abs_url('/sitemap.xml')}\n", sitemap=False)

    def _write_search_index(self) -> None:
        """Generates a compact JSON search index for client-side search functionality."""
        scfg = self.cfg.get("search")
        if not scfg:
            return
        limit = int(scfg.get("text_length", 4000))
        docs = [d for d in self.site.posts + self.site.pages if d.meta.get("search", True) is not False]
        index = [{
            "title": d.title,
            "url": self.url_for(d.url),
            "date": d.date.strftime("%Y-%m-%d") if d.date else None,
            "kind": d.kind,
            "tags": [t.name for t in d.tags],
            "summary": d.summary,
            "text": strip_tags(d.content)[:limit],
        } for d in docs]
        self._write(scfg["path"], json.dumps(index, ensure_ascii=False, separators=(",", ":")), sitemap=False)


# Injected into HTML bodies during development mode to trigger automatic browser reload on rebuild.
LIVERELOAD_SNIPPET = """<script>(()=>{let b=null;const p=async()=>{try{const r=await fetch("/__roci__/build",{cache:"no-store"});const v=await r.text();if(b&&v!==b){location.reload();return}b=v}catch(e){}setTimeout(p,800)};p()})();</script>
"""

# HTML template for page aliases/redirects using meta refresh and canonical link tags.
REDIRECT_TEMPLATE = """<!doctype html>
<html lang="en"><head><meta charset="utf-8"><title>Redirecting… {title}</title>
<link rel="canonical" href="{url}"><meta http-equiv="refresh" content="0; url={url}">
<meta name="robots" content="noindex"></head>
<body><p>Course correction: <a href="{url}">{title}</a></p></body></html>
"""


# ─────────────────────────────────────────────────────────────── CONSOLE COMMANDS


def make_builder(args, overrides: dict | None = None, output: Path | None = None, dev: bool = False) -> Builder:
    """Helper factory that creates a configured Builder instance from parsed CLI arguments."""
    root = Path(args.root).resolve()
    ov = {"url": getattr(args, "url", None), "base_path": getattr(args, "base_path", None)}
    ov.update(overrides or {})
    cfg = load_config(root, args.config, ov)
    out = output or (Path(args.output).resolve() if getattr(args, "output", None) else None)
    return Builder(root, cfg, drafts=getattr(args, "drafts", False), future=getattr(args, "future", False),
                   dev=dev, output=out)


def run_build(builder: Builder, quiet: bool = False) -> BuildStats:
    """Executes the builder and logs generation metrics unless quiet mode is requested."""
    stats = builder.build()
    if not quiet:
        rel = os.path.relpath(builder.output, Path.cwd())
        info(f"Burn complete: {stats.posts} posts, {stats.pages} pages, {stats.files} files → "
             f"{Color.wrap('1', rel)} in {stats.seconds:.2f}s")
    return stats


def cmd_build(args) -> int:
    """CLI handler for `build` subcommand: compiles static site assets and templates."""
    run_build(make_builder(args), args.quiet)
    return 0


def cmd_clean(args) -> int:
    """CLI handler for `clean` subcommand: removes build output and temporary cache directories."""
    b = make_builder(args)
    for path in (b.output, b.output.with_name(b.output.name + ".building"), b.root / ".roci"):
        if path.exists():
            shutil.rmtree(path)
            info(f"removed {os.path.relpath(path)}")
    return 0


def _watch_paths(b: Builder, config_path: Path) -> list[Path]:
    """Returns all filesystem paths and directories monitored for live change detection."""
    return [config_path, b.content_dir, b.static_dir, b.data_dir, b.site_templates, b.theme_dir]


def _snapshot(paths: list[Path]) -> dict[str, int]:
    """Captures modification timestamps of all tracked files for change polling."""
    state: dict[str, int] = {}
    for base in paths:
        if base.is_file():
            state[str(base)] = base.stat().st_mtime_ns
        elif base.is_dir():
            for p in base.rglob("*"):
                try:
                    if p.is_file():
                        state[str(p)] = p.stat().st_mtime_ns
                except OSError:
                    pass
    return state


def cmd_serve(args) -> int:
    """CLI handler for `serve` subcommand: starts an HTTP dev server with background file watching and live reload."""
    local = f"http://{args.host}:{args.port}"
    overrides = {"url": local, "base_path": ""}
    # Dev builds bake in localhost URLs, so they never touch the real output_dir.
    serve_out = Path(args.root).resolve() / ".roci" / "serve"
    builder = make_builder(args, overrides, output=serve_out, dev=not args.no_reload)
    out_dir = builder.output
    config_path = builder.root / args.config
    build_id = {"value": str(time.time())}

    def rebuild(first: bool = False) -> None:
        try:
            b = builder if first else make_builder(args, overrides, output=serve_out, dev=not args.no_reload)
            run_build(b)
            build_id["value"] = str(time.time())
        except BuildError as exc:
            warn(str(exc))
        except Exception as exc:  # keep the server alive no matter what
            warn(f"build crashed: {exc!r}")

    rebuild(first=True)

    def watch() -> None:
        paths = _watch_paths(builder, config_path)
        last = _snapshot(paths)
        while True:
            time.sleep(0.6)
            current = _snapshot(paths)
            if current != last:
                changed = sorted(set(current) ^ set(last) | {k for k in current if last.get(k) != current[k]})
                info(f"change detected: {os.path.relpath(changed[0])}" + (f" (+{len(changed) - 1})" if len(changed) > 1 else ""))
                rebuild()
                last = _snapshot(paths)

    threading.Thread(target=watch, daemon=True).start()

    class Handler(http.server.SimpleHTTPRequestHandler):
        def __init__(self, *a, **kw):
            super().__init__(*a, directory=str(out_dir), **kw)

        def do_GET(self):
            # Endpoint polled by LIVERELOAD_SNIPPET in browser to trigger reload on build ID timestamp change.
            if self.path.startswith("/__roci__/build"):
                body = build_id["value"].encode()
                self.send_response(200)
                self.send_header("Content-Type", "text/plain")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
                return
            super().do_GET()

        def end_headers(self):
            # Prevent browser caching during local development for instantaneous update visibility.
            self.send_header("Cache-Control", "no-store")
            super().end_headers()

        def send_error(self, code, message=None, explain=None):
            # Serve custom 404.html page if generated and available.
            page = out_dir / "404.html"
            if code == 404 and page.exists():
                body = page.read_bytes()
                self.send_response(404)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
                return
            super().send_error(code, message, explain)

        def log_message(self, fmt, *a):
            if args.verbose:
                super().log_message(fmt, *a)

    server = http.server.ThreadingHTTPServer((args.host, args.port), Handler)
    info(f"Tightbeam open at {Color.wrap('1;36', local)}  (drafts: {'on' if args.drafts else 'off'}, Ctrl+C to stop)")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print()
        info("Tightbeam closed. Taki, kopeng.")
    return 0


def cmd_new(args) -> int:
    """CLI handler for `new` subcommand: scaffolds new post or page with YAML front matter."""
    root = Path(args.root).resolve()
    cfg = load_config(root, args.config)
    tz = ZoneInfo(cfg["timezone"])
    now = dt.datetime.now(tz).replace(microsecond=0)
    slug = slugify(args.title)
    content = root / cfg["content_dir"]
    if args.kind == "post":
        name = f"{now:%Y-%m-%d}-{slug}"
        target = content / cfg["posts_dir"] / (f"{name}/index.md" if args.bundle else f"{name}.md")
        meta = {"title": args.title, "date": now.isoformat(), "tags": as_list(args.tags), "draft": not args.publish}
    else:
        target = content / f"{(args.path or slug).strip('/')}.md"
        meta = {"title": args.title}
    if target.exists():
        raise BuildError(f"{target.relative_to(root)} already exists")
    target.parent.mkdir(parents=True, exist_ok=True)
    fm = yaml.safe_dump(meta, sort_keys=False, allow_unicode=True)
    target.write_text(f"---\n{fm}---\n\nWrite something brilliant.\n", "utf-8")
    info(f"created {target.relative_to(root)}")
    if args.kind == "post" and not args.publish:
        info("it's a draft — preview with `roci.py serve --drafts`, set draft: false to publish")
    return 0


HREF_RE = re.compile(r"""\s(?:href|src)=(["'])(.*?)\1""", re.I)


def cmd_check(args) -> int:
    """CLI handler for `check` subcommand: audits built HTML files for broken internal links and missing assets."""
    b = make_builder(args)
    run_build(b, quiet=True)
    base = b.cfg["base_path"]
    broken: list[tuple[str, str]] = []
    pages = sorted(b.output.rglob("*.html"))
    for page in pages:
        rel = page.relative_to(b.output)
        page_url = "/" + rel.as_posix()
        for _, raw in HREF_RE.findall(page.read_text("utf-8")):
            link = html.unescape(raw).strip()
            if not link or re.match(r"^([a-z][a-z0-9+.-]*:|//|#)", link, re.I):
                continue
            path = urlsplit(link).path
            if path.startswith("/"):
                if base and not (path == base or path.startswith(base + "/")):
                    broken.append((page_url, link))
                    continue
                path = path[len(base):] or "/"
            else:
                path = os.path.normpath(os.path.join(os.path.dirname(page_url), path))
            target = b.output / unquote(path).lstrip("/")
            if not (target.is_file() or (target / "index.html").is_file()):
                broken.append((page_url, link))
    if broken:
        for page_url, link in broken:
            warn(f"{page_url} → {link}")
        print(f"\n{len(broken)} broken internal link(s) across {len(pages)} pages.")
        return 1
    info(f"All {len(pages)} pages checked. No broken links. Doors and corners clear.")
    return 0


def cmd_deploy(args) -> int:
    """CLI handler for `deploy` subcommand: executes configured deployment commands for target environments."""
    root = Path(args.root).resolve()
    cfg = load_config(root, args.config)
    targets: dict = (cfg.get("deploy") or {}).get("targets") or {}
    names = args.targets or as_list((cfg.get("deploy") or {}).get("default"))
    if args.all:
        names = list(targets)
    if not names:
        print("Deploy targets in site.yml:" if targets else "No deploy targets configured in site.yml.")
        for name, t in targets.items():
            t = t if isinstance(t, dict) else {"command": t}
            print(f"  {Color.wrap('1', name):<20} {t.get('description') or t['command']}")
        return 0 if targets else 1

    main_build: Builder | None = None
    for name in names:
        if name not in targets:
            raise BuildError(f"unknown deploy target '{name}' (have: {', '.join(targets) or 'none'})")
        t = targets[name] if isinstance(targets[name], dict) else {"command": targets[name]}
        overrides = {k: t[k] for k in ("url", "base_path") if k in t}
        if overrides:  # this host needs its own URLs, so it gets its own build
            out = root / ".roci" / "deploy" / name
            builder = make_builder(args, overrides, output=out)
            if not args.dry_run:
                run_build(builder)
        else:
            if main_build is None:
                main_build = make_builder(args)
                if not args.no_build and not args.dry_run:
                    run_build(main_build)
            builder = main_build
        command = str(t["command"]).format(output=builder.output, target=name, url=builder.cfg["url"])
        info(f"[{name}] {command}")
        if args.dry_run:
            continue
        env = dict(os.environ, ROCI_OUTPUT=str(builder.output), ROCI_TARGET=name, ROCI_URL=builder.cfg["url"])
        result = subprocess.run(command, shell=True, cwd=root, env=env)
        if result.returncode != 0:
            warn(f"[{name}] failed with exit code {result.returncode}")
            if not args.stay_on_target:
                return result.returncode
    return 0


def main(argv: list[str] | None = None) -> int:
    """Main CLI entry point configuring argument parsers and delegating to subcommands."""
    # Redirected output on Windows defaults to a legacy code page that lacks our status symbols.
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="backslashreplace")
    parser = argparse.ArgumentParser(prog="roci", description="Rocinante — a legitimate-salvage static site generator.")
    parser.add_argument("--version", action="version", version=f"Rocinante {__version__}")
    parser.add_argument("--root", default=".", help="site root (default: current directory)")
    parser.add_argument("--config", default="site.yml", help="config file, relative to root")
    sub = parser.add_subparsers(dest="command", required=True)

    def build_opts(p, output=True):
        p.add_argument("--drafts", action="store_true", help="include drafts")
        p.add_argument("--future", action="store_true", help="include future-dated posts")
        if output:
            p.add_argument("--url", help="override site url")
            p.add_argument("--base-path", help="override base_path (e.g. /blog for a sub-folder host)")
            p.add_argument("--output", help="override output directory")

    p = sub.add_parser("build", help="render the site")
    build_opts(p)
    p.add_argument("-q", "--quiet", action="store_true")
    p.set_defaults(func=cmd_build)

    p = sub.add_parser("serve", help="build, serve and rebuild on change, with live reload")
    build_opts(p, output=False)
    p.add_argument("--host", default="127.0.0.1")
    p.add_argument("--port", type=int, default=4000)
    p.add_argument("--no-reload", action="store_true", help="disable the live-reload script")
    p.add_argument("-v", "--verbose", action="store_true", help="log every request")
    p.set_defaults(func=cmd_serve)

    p = sub.add_parser("new", help="scaffold a post or page")
    p.add_argument("kind", choices=["post", "page"])
    p.add_argument("title")
    p.add_argument("--tags", default="", help="comma-separated tags (posts)")
    p.add_argument("--bundle", action="store_true", help="create a folder with index.md (posts)")
    p.add_argument("--publish", action="store_true", help="don't mark the post as a draft")
    p.add_argument("--path", help="page path under content/, e.g. projects/roci")
    p.set_defaults(func=cmd_new)

    p = sub.add_parser("check", help="build and report broken internal links")
    build_opts(p)
    p.set_defaults(func=cmd_check)

    p = sub.add_parser("deploy", help="build and run the deploy commands configured in site.yml")
    p.add_argument("targets", nargs="*", help="target names (default: deploy.default)")
    p.add_argument("--all", action="store_true", help="deploy to every configured target")
    p.add_argument("--no-build", action="store_true", help="ship the existing output as-is")
    p.add_argument("--dry-run", action="store_true", help="print the commands without running them")
    p.add_argument("--keep-going", "--stay-on-target", dest="stay_on_target", action="store_true", help="continue past a failed target")
    p.set_defaults(func=cmd_deploy)

    p = sub.add_parser("clean", help="delete build output")
    p.set_defaults(func=cmd_clean)

    args = parser.parse_args(argv)
    try:
        return args.func(args)
    except BuildError as exc:
        print(Color.wrap("31", "✖ roci: ") + str(exc), file=sys.stderr)
        return 1


# And finally...our main entrypoint
if __name__ == "__main__":
    sys.exit(main())
