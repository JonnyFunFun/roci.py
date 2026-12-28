#!/usr/bin/env python3
"""Validate flat docs/*.md pages and build GitHub-wiki-compatible Markdown."""

import argparse
from pathlib import Path
import re
from urllib.parse import unquote, urlsplit

from markdown_it import MarkdownIt


ROOT = Path(__file__).resolve().parents[2]
LINK = re.compile(r"(?P<prefix>\]\()(?P<target>[^\s)]+)(?P<suffix>\))")


def build(source: Path, output: Path) -> None:
    pages = {path.name: path for path in source.glob("*.md")}
    for required in ("Home.md", "_Sidebar.md", "_Footer.md"):
        if required not in pages:
            raise ValueError(f"Missing required page: {required}")
    if output == source or source in output.parents or output in source.parents:
        raise ValueError("Output must be separate from the documentation sources")

    parser = MarkdownIt("commonmark")
    rendered = {}
    for name, path in sorted(pages.items()):
        content = path.read_text(encoding="utf-8")
        # Validate parsed links, so links shown as code examples are ignored.
        for token in parser.parse(content):
            for child in token.children or []:
                if child.type not in ("link_open", "image"):
                    continue
                target = child.attrGet("href" if child.type == "link_open" else "src")
                url = urlsplit(target)
                if url.scheme or url.netloc or not url.path:
                    continue
                if unquote(url.path) not in pages:
                    raise ValueError(f"{name}: missing local page {target!r}; use flat .md links")

        # Rewrite only prose. Preserve fenced and inline code literally.
        def rewrite(match: re.Match) -> str:
            target = match.group("target")
            url = urlsplit(target)
            if not url.scheme and not url.netloc and unquote(url.path) in pages:
                target = target.replace(url.path, url.path[:-3], 1)
            return match.group("prefix") + target + match.group("suffix")

        lines = content.splitlines(keepends=True)
        for token in parser.parse(content):
            if token.type == "inline" and token.map:
                for index in range(*token.map):
                    pieces = re.split(r"(`+[^`]*`+)", lines[index])
                    lines[index] = "".join(
                        piece if i % 2 else LINK.sub(rewrite, piece)
                        for i, piece in enumerate(pieces)
                    )
        rendered[name] = "".join(lines)

    output.mkdir(parents=True, exist_ok=True)
    for stale in output.glob("*.md"):
        if stale.name not in rendered:
            stale.unlink()
    for name, content in rendered.items():
        (output / name).write_text(content, encoding="utf-8")
    print(f"Built {len(rendered)} wiki pages in {output}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, default=ROOT / "docs")
    parser.add_argument("--output", type=Path, default=ROOT / ".roci" / "wiki")
    args = parser.parse_args()
    try:
        build(args.source.resolve(), args.output.resolve())
    except ValueError as exc:
        parser.exit(1, f"wiki: {exc}\n")


if __name__ == "__main__":
    main()
