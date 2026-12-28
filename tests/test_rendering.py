import copy
import datetime as dt
import unittest

import roci

from tests.support import SiteTestCase


class ConfigurationTests(SiteTestCase):
    def test_theme_site_and_cli_precedence_with_nested_defaults(self):
        defaults = copy.deepcopy(roci.DEFAULT_CONFIG)
        self.write("themes/test/theme.yml", "title: Theme\npagination:\n  per_page: 3\nauthor:\n  name: Theme author\n")
        self.save_config(title="Site", author={"email": "author@example.test"})
        cfg = roci.load_config(self.root, overrides={"title": "CLI", "url": "https://example.test/", "base_path": "blog/"})
        self.assertEqual(cfg["title"], "CLI")
        self.assertEqual(cfg["pagination"], {"per_page": 3, "path": "/page/{n}/"})
        self.assertEqual(cfg["author"], {"name": "Theme author", "email": "author@example.test"})
        self.assertEqual(cfg["url"], "https://example.test")
        self.assertEqual(cfg["base_path"], "/blog")
        self.assertEqual(roci.DEFAULT_CONFIG, defaults)

    def test_missing_config_and_theme_have_actionable_errors(self):
        with self.assertRaisesRegex(roci.BuildError, "no missing.yml"):
            roci.load_config(self.root, "missing.yml")
        self.save_config(theme="absent")
        with self.assertRaisesRegex(roci.BuildError, "theme 'absent' not found"):
            self.builder()

    def test_output_cannot_replace_sources_or_their_parent(self):
        for output in (self.root, self.root.parent, self.root / "content", self.root / "themes/test"):
            with self.subTest(output=output):
                with self.assertRaisesRegex(roci.BuildError, "would clobber"):
                    self.builder(output=output)


class MarkdownTests(unittest.TestCase):
    def renderer(self, **changes):
        cfg = copy.deepcopy(roci.DEFAULT_CONFIG)
        cfg.update(changes)
        return roci.Markdown(cfg)

    def test_headings_have_unique_ids_and_structured_toc(self):
        html, toc = self.renderer().render("## Equipment list\n\n### Café `setup`\n\n## Equipment list\n")
        self.assertEqual(toc, [
            {"level": 2, "id": "equipment-list", "text": "Equipment list"},
            {"level": 3, "id": "cafe-setup", "text": "Café setup"},
            {"level": 2, "id": "equipment-list-1", "text": "Equipment list"},
        ])
        self.assertIn('href="#equipment-list-1"', html)

    def test_markdown_urls_receive_base_path_and_images_are_lazy(self):
        html, _ = self.renderer(base_path="/blog").render(
            "[About](/about/) [Section](#details) [External](https://other.test/)\n\n"
            "![Shared](/img/shared.png) ![Local](local.png)\n"
        )
        self.assertIn('href="/blog/about/"', html)
        self.assertIn('href="#details"', html)
        self.assertIn('href="https://other.test/"', html)
        self.assertIn('rel="noopener"', html)
        self.assertIn('src="/blog/img/shared.png"', html)
        self.assertIn('src="local.png"', html)
        self.assertIn('loading="lazy"', html)
        self.assertIn('decoding="async"', html)

    def test_code_captions_and_unknown_languages_escape_html(self):
        html, _ = self.renderer().render('```not-a-real-language title="<source>.txt"\n<script>alert(1)</script>\n```')
        self.assertIn('&lt;source&gt;.txt', html)
        self.assertIn('&lt;script&gt;', html)
        self.assertNotIn('<script>', html)
        highlighted, _ = self.renderer().render('```python:app.py\nprint("hello")\n```')
        self.assertIn('app.py', highlighted)
        self.assertIn('<span', highlighted)

    def test_callouts_tables_and_strikethrough(self):
        html, _ = self.renderer().render(
            "> [!WARNING]\n> Check the cable.\n\n"
            "| Part | Count |\n| --- | --- |\n| Bolt | 2 |\n\n~~old~~\n"
        )
        self.assertIn('class="alert alert-warning"', html)
        self.assertIn('class="alert-title">Warning', html)
        self.assertIn('class="table-wrap"', html)
        self.assertIn('<s>old</s>', html)

    def test_plain_text_excludes_scripts_and_renderer_chrome(self):
        html, _ = self.renderer().render('## Heading\n\n```text:secret-caption.txt\nvisible\n```\n<script>invisible</script>')
        self.assertEqual(roci.strip_tags(html), "Heading visible")


class DateTests(unittest.TestCase):
    def test_dates_and_naive_datetimes_use_site_timezone(self):
        timezone = dt.timezone(dt.timedelta(hours=-5))
        for value in (dt.date(2020, 1, 2), "2020-01-02", dt.datetime(2020, 1, 2)):
            with self.subTest(value=value):
                self.assertEqual(roci.coerce_datetime(value, timezone), dt.datetime(2020, 1, 2, tzinfo=timezone))

    def test_aware_dates_are_converted_and_invalid_dates_rejected(self):
        timezone = dt.timezone(dt.timedelta(hours=-5))
        self.assertEqual(roci.coerce_datetime("2020-01-02T02:00:00Z", timezone), dt.datetime(2020, 1, 1, 21, tzinfo=timezone))
        for value in ("not-a-date", 42):
            with self.subTest(value=value), self.assertRaises(ValueError):
                roci.coerce_datetime(value, timezone)
