"""Regression checks for wiki navigation and preservation of code examples."""

from pathlib import Path
import tempfile
import unittest

from build_wiki import build


class WikiBuildTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.source = self.root / "docs"
        self.output = self.root / "wiki"
        self.source.mkdir()
        for name in ("Home.md", "_Sidebar.md", "_Footer.md", "Guide.md"):
            self.write(name, "# Example\n")

    def write(self, name, text):
        (self.source / name).write_text(text, encoding="utf-8")

    def test_rewrites_navigation_and_preserves_fragments_and_external_links(self):
        self.write("Home.md", "[Guide](Guide.md#setup) [Web](https://example.com/a.md)\n")
        build(self.source, self.output)
        self.assertEqual(
            (self.output / "Home.md").read_text(),
            "[Guide](Guide#setup) [Web](https://example.com/a.md)\n",
        )

    def test_preserves_code_examples(self):
        text = (
            "`[Example](Missing.md)` and [Guide](Guide.md)\n\n"
            "````markdown\n[Example](Missing.md)\n```\n````\n\n"
            "    [Example](Missing.md)\n"
        )
        self.write("Home.md", text)
        build(self.source, self.output)
        self.assertEqual(
            (self.output / "Home.md").read_text(),
            text.replace("and [Guide](Guide.md)", "and [Guide](Guide)"),
        )

    def test_rejects_missing_local_links_before_writing(self):
        self.write("Home.md", "[Missing](Missing.md)\n")
        with self.assertRaisesRegex(ValueError, "missing local page"):
            build(self.source, self.output)
        self.assertFalse(self.output.exists())

    def test_rejects_missing_landing_page(self):
        (self.source / "Home.md").unlink()
        with self.assertRaisesRegex(ValueError, "Missing required page: Home.md"):
            build(self.source, self.output)

    def test_removes_deleted_pages_on_rebuild(self):
        build(self.source, self.output)
        (self.source / "Guide.md").unlink()
        build(self.source, self.output)
        self.assertFalse((self.output / "Guide.md").exists())

    def test_rejects_output_overlapping_sources(self):
        for output in (self.source, self.source / "generated", self.root):
            with self.subTest(output=output):
                with self.assertRaisesRegex(ValueError, "Output must be separate"):
                    build(self.source, output)


if __name__ == "__main__":
    unittest.main()
