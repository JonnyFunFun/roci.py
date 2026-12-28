import json
import os
import shlex
import subprocess
import sys
from unittest.mock import patch

import roci
import yaml

from tests.support import PROJECT, SiteTestCase


class CommandTests(SiteTestCase):
    def test_redirected_output_is_utf8_under_a_legacy_code_page(self):
        self.document("content/about.md", title="About")
        env = dict(os.environ, PYTHONIOENCODING="cp1252")
        for args, expected in ((["--help"], "\u2014"), (["build"], "\u25b8")):
            with self.subTest(args=args):
                result = subprocess.run(
                    [sys.executable, str(PROJECT / "roci.py"), "--root", str(self.root), *args],
                    env=env, capture_output=True, timeout=120,
                )
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertIn(expected, result.stdout.decode("utf-8"))

    def test_new_bundle_is_a_draft_with_tags_and_refuses_overwrite(self):
        status, stdout, stderr = self.cli("new", "post", "Photo journal", "--bundle", "--tags", "space, python")
        self.assertEqual(status, 0, stderr)
        files = list((self.root / "content/posts").glob("*-photo-journal/index.md"))
        self.assertEqual(len(files), 1)
        original = files[0].read_text()
        meta = yaml.safe_load(original.split("---", 2)[1])
        self.assertEqual(meta["title"], "Photo journal")
        self.assertEqual(meta["tags"], ["space", "python"])
        self.assertTrue(meta["draft"])
        self.assertIn("serve --drafts", stdout)
        status, _, stderr = self.cli("new", "post", "Photo journal", "--bundle")
        self.assertEqual(status, 1)
        self.assertIn("already exists", stderr)
        self.assertEqual(files[0].read_text(), original)

    def test_new_published_post_and_nested_page(self):
        status, _, stderr = self.cli("new", "post", "Release", "--publish")
        self.assertEqual(status, 0, stderr)
        post = next((self.root / "content/posts").glob("*-release.md"))
        self.assertFalse(yaml.safe_load(post.read_text().split("---", 2)[1])["draft"])
        status, _, stderr = self.cli("new", "page", "Roci project", "--path", "projects/roci")
        self.assertEqual(status, 0, stderr)
        self.assertTrue((self.root / "content/projects/roci.md").is_file())

    def test_build_respects_alternate_config_output_and_url_overrides(self):
        self.document("content/about.md", title="About")
        self.write("alternate.yml", "theme: test\ntitle: Alternate\n")
        output = self.root / "custom output"
        with patch("sys.stdout"):
            status = roci.main([
                "--root", str(self.root), "--config", "alternate.yml", "build",
                "--output", str(output), "--url", "https://alternate.test", "--base-path", "/blog", "--quiet",
            ])
        self.assertEqual(status, 0)
        self.assertIn("https://alternate.test/blog/about/", (output / "sitemap.xml").read_text())
        self.assertFalse(self.output.exists())

    def test_check_accepts_relative_encoded_and_external_links(self):
        self.document("content/about.md", "[Home](/) [Section](#section) [External](https://example.invalid/)\n\n![Logo](/img/a%20b.svg?v=1)")
        self.document("content/posts/2020-01-01-gallery/index.md", "[About](/about/)\n\n![Local](photo.svg)")
        self.write("static/img/a b.svg", "<svg/>")
        self.write("content/posts/2020-01-01-gallery/photo.svg", "<svg/>")
        status, stdout, stderr = self.cli("check", "--base-path", "/blog")
        self.assertEqual(status, 0, stdout + stderr)
        self.assertIn("No broken links", stdout)

    def test_check_reports_missing_links_and_assets(self):
        self.document("content/about.md", "[Missing](/missing/)\n\n![Missing](photo.svg)")
        status, stdout, stderr = self.cli("check")
        self.assertEqual(status, 1)
        self.assertIn("2 broken internal link(s)", stdout)
        self.assertIn("/missing/", stderr)
        self.assertIn("photo.svg", stderr)

    def test_check_catches_raw_html_urls_missing_the_base_path(self):
        self.document("content/about.md", '<a href="/about/">About</a>')
        status, _, stderr = self.cli("check", "--base-path", "/blog")
        self.assertEqual(status, 1)
        self.assertIn("/about/", stderr)

    def test_clean_removes_generated_files_and_preserves_source(self):
        source = self.document("content/about.md", "Keep me.")
        self.build()
        self.write("_site.building/partial.html", "partial")
        self.write(".roci/serve/index.html", "preview")
        status, _, stderr = self.cli("clean")
        self.assertEqual(status, 0, stderr)
        self.assertFalse(self.output.exists())
        self.assertFalse((self.root / "_site.building").exists())
        self.assertFalse((self.root / ".roci").exists())
        self.assertIn("Keep me.", source.read_text())

    def test_executable_reports_version_and_returns_nonzero_for_bad_site(self):
        version = subprocess.run([sys.executable, str(PROJECT / "roci.py"), "--version"], capture_output=True, text=True)
        self.assertEqual(version.returncode, 0, version.stderr)
        self.assertIn(roci.__version__, version.stdout)
        (self.root / "site.yml").unlink()
        build = subprocess.run([sys.executable, str(PROJECT / "roci.py"), "--root", str(self.root), "build"], capture_output=True, text=True)
        self.assertEqual(build.returncode, 1)
        self.assertIn("no site.yml", build.stderr)

    def test_package_metadata_and_pyproject_config(self):
        pyproject_path = PROJECT / "pyproject.toml"
        self.assertTrue(pyproject_path.exists())
        content = pyproject_path.read_text("utf-8")
        self.assertIn('name = "roci-py"', content)
        self.assertIn('roci = "roci:main"', content)
        self.assertIn('roci-py = "roci:main"', content)

    def test_notice_and_license_documentation(self):
        notice_path = PROJECT / "NOTICE.md"
        readme_path = PROJECT / "README.md"
        self.assertTrue(notice_path.exists())
        self.assertTrue(readme_path.exists())
        notice_content = notice_path.read_text("utf-8")
        readme_content = readme_path.read_text("utf-8")
        self.assertIn("Third-Party Notices and Licenses", notice_content)
        self.assertIn("Jinja2", notice_content)
        self.assertIn("markdown-it-py", notice_content)
        self.assertIn("Pygments", notice_content)
        self.assertIn("PyYAML", notice_content)
        self.assertIn("NOTICE.md", readme_content)


class DeploymentTests(SiteTestCase):
    def configure_targets(self, default=None):
        self.save_config(deploy={
            "default": default or [],
            "targets": {
                "first": {"command": 'upload "{output}" {target} {url}'},
                "second": {"command": 'upload "{output}" {target} {url}'},
                "preview": {"command": 'upload "{output}" {target} {url}', "url": "https://preview.test", "base_path": "/preview"},
            },
        })

    def record_uploads_locally(self):
        # A real subprocess verifies shell quoting, cwd, arguments, and env without a network upload.
        self.write("record.py", (
            "import json, os, pathlib, sys\n"
            "output, target, url = sys.argv[1:]\n"
            "record = dict(output=output, target=target, url=url, cwd=os.getcwd(), "
            "env={key: os.environ[key] for key in ('ROCI_OUTPUT', 'ROCI_TARGET', 'ROCI_URL')})\n"
            "with open('uploads.jsonl', 'a') as stream:\n"
            "    stream.write(json.dumps(record) + '\\n')\n"
            "pathlib.Path(output, target + '.marker').touch()\n"
        ))
        for target in self.config["deploy"]["targets"].values():
            target["command"] = f'{shlex.quote(sys.executable)} record.py "{{output}}" "{{target}}" "{{url}}"'
        self.save_config()

    def test_dry_run_formats_commands_without_building_or_uploading(self):
        self.configure_targets()
        with patch.object(roci.subprocess, "run") as upload:
            status, stdout, stderr = self.cli("deploy", "--all", "--dry-run")
        self.assertEqual(status, 0, stderr)
        upload.assert_not_called()
        self.assertFalse(self.output.exists())
        self.assertFalse((self.root / ".roci").exists())
        self.assertIn(str(self.root / ".roci/deploy/preview"), stdout)
        self.assertIn("https://preview.test", stdout)

    def test_no_default_lists_targets_without_uploading(self):
        self.configure_targets()
        with patch.object(roci.subprocess, "run") as upload:
            status, stdout, stderr = self.cli("deploy")
        self.assertEqual(status, 0, stderr)
        self.assertIn("Deploy targets in site.yml", stdout)
        self.assertIn("preview", stdout)
        upload.assert_not_called()
        self.assertFalse(self.output.exists())

    def test_default_explicit_and_all_target_selection(self):
        self.configure_targets(default=["second"])
        for args, expected in (
            (("deploy", "--no-build"), ["second"]),
            (("deploy", "second", "first", "--no-build"), ["second", "first"]),
            (("deploy", "second", "--all", "--no-build"), ["first", "second", "preview"]),
        ):
            with self.subTest(args=args):
                with patch.object(roci.subprocess, "run", return_value=subprocess.CompletedProcess("upload", 0)) as upload:
                    status, _, stderr = self.cli(*args)
                self.assertEqual(status, 0, stderr)
                self.assertEqual([call.kwargs["env"]["ROCI_TARGET"] for call in upload.call_args_list], expected)

    def test_unknown_target_fails_before_uploading(self):
        self.configure_targets()
        with patch.object(roci.subprocess, "run") as upload:
            status, _, stderr = self.cli("deploy", "missing")
        self.assertEqual(status, 1)
        self.assertIn("unknown deploy target", stderr)
        upload.assert_not_called()

    def test_real_local_commands_share_normal_build_and_use_separate_preview_build(self):
        self.configure_targets()
        self.record_uploads_locally()
        self.document("content/about.md", title="About")
        status, stdout, stderr = self.cli("deploy", "--all")
        self.assertEqual(status, 0, stdout + stderr)
        records = [json.loads(line) for line in (self.root / "uploads.jsonl").read_text().splitlines()]
        self.assertEqual([item["target"] for item in records], ["first", "second", "preview"])
        for item in records:
            with self.subTest(target=item["target"]):
                self.assertEqual(item["cwd"], str(self.root))
                self.assertEqual(item["env"], {"ROCI_OUTPUT": item["output"], "ROCI_TARGET": item["target"], "ROCI_URL": item["url"]})
        self.assertEqual(records[0]["output"], str(self.output))
        self.assertEqual(records[1]["output"], str(self.output))
        self.assertTrue((self.output / "first.marker").exists())
        self.assertTrue((self.output / "second.marker").exists())
        self.assertEqual(records[2]["output"], str(self.root / ".roci/deploy/preview"))
        self.assertEqual(records[2]["url"], "https://preview.test")
        self.assertIn("https://preview.test/preview/about/", (self.root / ".roci/deploy/preview/sitemap.xml").read_text())

    def test_no_build_preserves_normal_output_but_rebuilds_override_target(self):
        self.configure_targets()
        self.record_uploads_locally()
        self.document("content/about.md", "Original.")
        self.build()
        self.document("content/about.md", "Changed.")
        status, stdout, stderr = self.cli("deploy", "first", "preview", "--no-build")
        self.assertEqual(status, 0, stdout + stderr)
        self.assertIn("Original.", self.html("about/index.html"))
        self.assertIn("Changed.", (self.root / ".roci/deploy/preview/about/index.html").read_text())

    def test_failed_upload_stops_and_returns_the_upload_exit_code(self):
        self.configure_targets()
        with patch.object(roci.subprocess, "run", return_value=subprocess.CompletedProcess("upload", 7)) as upload:
            status, _, stderr = self.cli("deploy", "first", "second", "--no-build")
        self.assertEqual(status, 7)
        self.assertEqual(upload.call_count, 1)
        self.assertIn("failed with exit code 7", stderr)

    def test_keep_going_attempts_remaining_targets_after_upload_failure(self):
        self.configure_targets()
        results = [subprocess.CompletedProcess("upload", 7), subprocess.CompletedProcess("upload", 0)]
        with patch.object(roci.subprocess, "run", side_effect=results) as upload:
            _, _, stderr = self.cli("deploy", "first", "second", "--no-build", "--keep-going")
        self.assertEqual(upload.call_count, 2)
        self.assertIn("failed with exit code 7", stderr)
