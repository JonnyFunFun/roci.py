"""Small, isolated sites shared by the application tests."""

from contextlib import redirect_stderr, redirect_stdout
import io
from pathlib import Path
import tempfile
import unittest

import roci
import yaml


PROJECT = Path(__file__).resolve().parents[1]


class SiteTestCase(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix="roci tests ")
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.output = self.root / "_site"
        (self.root / "content/posts").mkdir(parents=True)
        self.config = {
            "theme": "test",
            "title": "Test & Example",
            "url": "https://example.test",
            "highlight_style": "none",
        }
        self.save_config()
        self.write("themes/test/templates/page.html", (
            "<!doctype html><html><head><title>{{ page.title }}</title></head>"
            "<body><h1>{{ page.title }}</h1>{{ page.content | safe }}</body></html>"
        ))
        self.write("themes/test/templates/post.html", '{% extends "page.html" %}')
        self.write("themes/test/templates/index.html", (
            "<html><body>{% for post in paginator.posts %}"
            '<a href="{{ url_for(post.url) }}">{{ post.title }}</a>{% endfor %}'
            '{% if paginator.prev_url %}<a href="{{ url_for(paginator.prev_url) }}">Previous</a>{% endif %}'
            '{% if paginator.next_url %}<a href="{{ url_for(paginator.next_url) }}">Next</a>{% endif %}'
            "</body></html>"
        ))
        self.write("themes/test/templates/taxonomy.html", (
            "{% for term in taxonomy.by_name if term.count %}"
            '<a href="{{ url_for(term.url) }}">{{ term.name }}:{{ term.count }}</a>{% endfor %}'
        ))
        self.write("themes/test/templates/term.html", (
            "{% for post in term.posts %}"
            '<a href="{{ url_for(post.url) }}">{{ post.title }}</a>{% endfor %}'
        ))

    def write(self, relative, text):
        path = self.root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        return path

    def document(self, relative, body="An example paragraph.", **meta):
        return self.write(relative, "---\n" + yaml.safe_dump(meta) + "---\n\n" + body + "\n")

    def save_config(self, **changes):
        self.config.update(changes)
        self.write("site.yml", yaml.safe_dump(self.config, sort_keys=False))

    def builder(self, **options):
        return roci.Builder(self.root, roci.load_config(self.root), **options)

    def build(self, **options):
        builder = self.builder(**options)
        builder.build()
        return builder

    def html(self, relative="index.html"):
        return (self.output / relative).read_text(encoding="utf-8")

    def cli(self, *args):
        stdout, stderr = io.StringIO(), io.StringIO()
        with redirect_stdout(stdout), redirect_stderr(stderr):
            status = roci.main(["--root", str(self.root), *args])
        return status, stdout.getvalue(), stderr.getvalue()
