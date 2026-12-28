import json
import shutil
import xml.etree.ElementTree as ET

import roci

from tests.support import PROJECT, SiteTestCase


ATOM = {"a": "http://www.w3.org/2005/Atom"}
SITEMAP = {"s": "http://www.sitemaps.org/schemas/sitemap/0.9"}


class BuildTests(SiteTestCase):
    def test_posts_pages_and_bundles_have_expected_urls_and_dates(self):
        self.document("content/posts/2020-01-02-first.md", title="First")
        self.document("content/posts/2020-02-03-gallery/index.md", title="Gallery")
        self.document("content/projects/roci.md", title="Project")
        builder = self.build()
        self.assertEqual([p.url for p in builder.site.posts], ["/posts/2020/02/gallery/", "/posts/2020/01/first/"])
        self.assertEqual(builder.site.posts[0].date.isoformat(), "2020-02-03T00:00:00+00:00")
        self.assertTrue((self.output / "projects/roci/index.html").is_file())

    def test_drafts_and_future_posts_require_independent_flags(self):
        self.document("content/posts/2020-01-01-public.md", title="Public")
        self.document("content/posts/2020-01-02-draft.md", title="Draft", draft=True)
        self.document("content/posts/2020-01-03-unpublished.md", title="Unpublished", published=False)
        self.document("content/posts/9999-01-01-future.md", title="Future")
        for options, expected in (
            ({}, {"Public"}),
            ({"drafts": True}, {"Public", "Draft", "Unpublished"}),
            ({"future": True}, {"Public", "Future"}),
            ({"drafts": True, "future": True}, {"Public", "Draft", "Unpublished", "Future"}),
        ):
            with self.subTest(options=options):
                self.assertEqual({p.title for p in self.build(**options).site.posts}, expected)

    def test_hidden_and_excluded_content_is_not_published(self):
        self.save_config(exclude=["scratch/*", "*.psd"])
        for path in ("content/_private/note.md", "content/.hidden.md", "content/scratch/test.md"):
            self.document(path, title="Hidden")
        self.write("static/source.psd", "source")
        self.document("content/about.md", title="About")
        builder = self.build()
        self.assertEqual([p.title for p in builder.site.pages], ["About"])
        self.assertFalse((self.output / "source.psd").exists())

    def test_bundle_assets_follow_custom_permalink_and_preserve_subdirectories(self):
        self.document("content/posts/2020-01-01-gallery/index.md", "![Photo](images/photo.svg)", permalink="/gallery/")
        self.write("content/posts/2020-01-01-gallery/images/photo.svg", "<svg/>")
        self.write("content/posts/2020-01-01-gallery/notes.pdf", "download")
        self.build()
        self.assertIn('src="images/photo.svg"', self.html("gallery/index.html"))
        self.assertEqual((self.output / "gallery/images/photo.svg").read_text(), "<svg/>")
        self.assertEqual((self.output / "gallery/notes.pdf").read_text(), "download")
        self.assertFalse((self.output / "posts/2020/01/gallery").exists())

    def test_excluded_bundles_do_not_leak_companion_files(self):
        self.document("content/posts/2020-01-01-draft/index.md", draft=True)
        self.document("content/posts/9999-01-01-future/index.md")
        for folder in ("2020-01-01-draft", "9999-01-01-future"):
            self.write(f"content/posts/{folder}/images/private.svg", "private")
        self.build()
        self.assertEqual(list(self.output.rglob("private.svg")), [])
        self.build(drafts=True, future=True)
        self.assertEqual(len(list(self.output.rglob("private.svg"))), 2)

    def test_pagination_taxonomies_and_adjacent_posts_exclude_unlisted_posts(self):
        self.save_config(pagination={"per_page": 1})
        self.document("content/posts/2020-01-01-first.md", title="First", tags=["Python"])
        self.document("content/posts/2020-01-02-secret.md", title="Secret", tags=["Python"], unlisted=True)
        self.document("content/posts/2020-01-03-last.md", title="Last", tags=["Python"])
        builder = self.build()
        self.assertIn("Last", self.html())
        self.assertNotIn("Secret", self.html())
        self.assertIn('href="/page/2/"', self.html())
        self.assertIn("First", self.html("page/2/index.html"))
        self.assertFalse((self.output / "page/3").exists())
        latest, earliest = builder.site.posts
        self.assertIs(latest.older, earliest)
        self.assertIs(earliest.newer, latest)
        self.assertEqual(builder.site.taxonomies["tags"].terms["python"].count, 2)
        self.assertNotIn("Secret", self.html("tags/python/index.html"))
        self.assertTrue((self.output / "posts/2020/01/secret/index.html").is_file())

    def test_custom_homepage_disables_automatic_pagination(self):
        self.save_config(pagination={"per_page": 1})
        for day in (1, 2):
            self.document(f"content/posts/2020-01-0{day}-post-{day}.md", title=f"Post {day}")
        self.document("content/index.md", "Custom welcome.", title="Home")
        self.build()
        self.assertIn("Custom welcome.", self.html())
        self.assertFalse((self.output / "page/2").exists())

    def test_feed_is_valid_xml_with_escaped_metadata_excerpt_and_limit(self):
        self.save_config(base_path="/blog", feed={"limit": 1, "full_content": False})
        self.document("content/posts/2020-01-01-old.md", title="Old")
        self.document("content/posts/2020-01-02-new.md", "Opening.\n\n<!--more-->\n\nRest of article.", title="New & <interesting>")
        self.build()
        feed = ET.parse(self.output / "feed.xml")
        self.assertEqual(feed.findtext("a:title", namespaces=ATOM), "Test & Example")
        entries = feed.findall("a:entry", ATOM)
        self.assertEqual(len(entries), 1)
        self.assertEqual(entries[0].findtext("a:title", namespaces=ATOM), "New & <interesting>")
        self.assertEqual(entries[0].find("a:link", ATOM).attrib["href"], "https://example.test/blog/posts/2020/01/new/")
        self.assertIn("Opening.", entries[0].findtext("a:content", namespaces=ATOM))
        self.assertNotIn("Rest of article", entries[0].findtext("a:content", namespaces=ATOM))

    def test_search_and_sitemap_respect_visibility_flags_and_base_path(self):
        self.save_config(base_path="/blog", search={"text_length": 5})
        self.document("content/posts/2020-01-01-listed.md", "abcdefghi", title="Listed")
        self.document("content/posts/2020-01-02-secret.md", title="Secret", unlisted=True)
        self.document("content/about.md", title="About", search=False, sitemap=False)
        self.build()
        search = json.loads((self.output / "search.json").read_text())
        self.assertEqual([(p["title"], p["text"]) for p in search], [("Listed", "abcde")])
        self.assertEqual(search[0]["url"], "/blog/posts/2020/01/listed/")
        sitemap = ET.parse(self.output / "sitemap.xml")
        urls = {item.text for item in sitemap.findall("s:url/s:loc", SITEMAP)}
        self.assertIn("https://example.test/blog/posts/2020/01/listed/", urls)
        self.assertNotIn("https://example.test/blog/posts/2020/01/secret/", urls)
        self.assertNotIn("https://example.test/blog/about/", urls)
        self.assertIn("https://example.test/blog/sitemap.xml", (self.output / "robots.txt").read_text())

    def test_redirect_aliases_target_absolute_url_without_entering_sitemap(self):
        self.save_config(base_path="/blog")
        self.document("content/about.md", title="About", aliases=["/old-about/"])
        self.build()
        self.assertIn("https://example.test/blog/about/", self.html("old-about/index.html"))
        self.assertNotIn("old-about", (self.output / "sitemap.xml").read_text())

    def test_site_data_templates_and_static_assets_override_theme_defaults(self):
        self.write("themes/test/data/team.yml", "name: Theme\n")
        self.write("data/team.json", '{"name": "Site"}')
        self.write("themes/test/assets/main.css", "theme")
        self.write("static/assets/main.css", "site")
        self.write("templates/page.html", '{{ site.data.team.name }} {{ page.content | safe }}')
        self.document("content/about.md", "Welcome to {{ site.title }}.", jinja=True)
        self.build()
        self.assertIn("Site <p>Welcome to Test &amp; Example.", self.html("about/index.html"))
        self.assertEqual((self.output / "assets/main.css").read_text(), "site")

    def test_custom_layout_and_missing_layout_fallback(self):
        self.write("templates/project.html", "Custom layout: {{ page.title }}")
        self.document("content/project.md", title="Observatory", layout="project")
        self.document("content/fallback.md", title="Fallback", layout="missing")
        self.build()
        self.assertEqual(self.html("project/index.html"), "Custom layout: Observatory")
        self.assertIn("<h1>Fallback</h1>", self.html("fallback/index.html"))

    def test_metadata_is_escaped_while_rendered_markdown_remains_html(self):
        self.document("content/about.md", "**Important**", title="<script>bad()</script>")
        self.build()
        html = self.html("about/index.html")
        self.assertIn("&lt;script&gt;bad()&lt;/script&gt;", html)
        self.assertIn("<strong>Important</strong>", html)
        self.assertNotIn("<script>", html)

    def test_asset_urls_change_when_asset_contents_change(self):
        self.save_config(base_path="/blog")
        self.write("templates/page.html", '{{ asset_url("assets/style.css") }}')
        self.document("content/about.md")
        self.write("themes/test/assets/style.css", "first")
        self.build()
        first = self.html("about/index.html")
        self.assertRegex(first, r"^/blog/assets/style\.css\?v=[0-9a-f]{10}$")
        self.write("themes/test/assets/style.css", "second")
        self.build()
        self.assertNotEqual(first, self.html("about/index.html"))

    def test_failed_build_preserves_previous_output_and_removes_staging(self):
        self.document("content/about.md", "Working version.")
        self.build()
        previous = self.html("about/index.html")
        self.write("content/about.md", "---\ntitle: [invalid\n---\n")
        with self.assertRaisesRegex(roci.BuildError, "bad front matter"):
            self.build()
        self.assertEqual(self.html("about/index.html"), previous)
        self.assertFalse((self.root / "_site.building").exists())

    def test_successful_rebuild_removes_stale_files(self):
        source = self.document("content/old.md")
        self.build()
        source.unlink()
        self.document("content/new.md")
        self.build()
        self.assertFalse((self.output / "old/index.html").exists())
        self.assertTrue((self.output / "new/index.html").is_file())
        self.assertFalse((self.root / "_site.old").exists())

    def test_non_mapping_front_matter_is_rejected(self):
        self.write("content/about.md", "---\n- invalid\n---\n")
        with self.assertRaisesRegex(roci.BuildError, "front matter must be a mapping"):
            self.build()

    def test_custom_robots_and_disabled_machine_outputs(self):
        self.save_config(feed=False, sitemap=False, search=False)
        self.write("static/robots.txt", "User-agent: *\nDisallow: /private/\n")
        self.build()
        for filename in ("feed.xml", "sitemap.xml", "search.json"):
            self.assertFalse((self.output / filename).exists())
        self.assertIn("Disallow: /private/", (self.output / "robots.txt").read_text())

    def test_live_reload_is_only_injected_in_development_html(self):
        self.document("content/about.md")
        self.build(dev=True)
        self.assertIn("/__roci__/build", self.html("about/index.html"))
        self.assertNotIn("/__roci__/build", (self.output / "feed.xml").read_text())
        self.build()
        self.assertNotIn("/__roci__/build", self.html("about/index.html"))

    def test_included_themes_build_and_pass_link_checks_under_a_base_path(self):
        for filename in ("favicon.ico", "apple-touch-icon.png", "img/favicon-32.png", "img/social-card.png", "img/avatar-128.png", "img/avatar-640.png"):
            self.write(f"static/{filename}", "link-check placeholder")
        self.document("content/about.md", title="About")
        self.document("content/posts/2020-01-01-first.md", "## Heading\n\nHello.", title="First", tags=["news"])
        for theme in ("expanse", "paper", "terminal"):
            with self.subTest(theme=theme):
                shutil.copytree(PROJECT / "themes" / theme, self.root / "themes" / theme)
                self.save_config(theme=theme, highlight_style="friendly")
                status, stdout, stderr = self.cli("check", "--base-path", "/blog")
                self.assertEqual(status, 0, stdout + stderr)
                self.assertTrue((self.output / "assets/css/highlight.css").is_file())
