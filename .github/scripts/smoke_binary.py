"""Exercise a release executable with no source tree or system timezone database."""

import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile


def smoke(command, version, root):
    env = dict(os.environ, PYTHONUTF8="1", PYTHONTZPATH="")
    for key in ("PYTHONPATH", "PYTHONHOME", "VIRTUAL_ENV"):
        env.pop(key, None)

    def run(*args, expected=0):
        result = subprocess.run(
            [*command, *args], cwd=root, env=env, capture_output=True,
            text=True, encoding="utf-8", timeout=120,
        )
        if result.returncode != expected:
            raise RuntimeError(f"{args}: exit {result.returncode}\n{result.stdout}\n{result.stderr}")
        return result

    run("--help")
    if run("--version").stdout.strip() != f"Rocinante {version}":
        raise RuntimeError("Executable reports the wrong release version")
    run("build", expected=1)  # Missing site.yml must fail rather than silently succeed.
    (root / "site.yml").write_text(json.dumps({
        "title": "Binary smoke site", "url": "https://example.test",
        "theme": "smoke", "timezone": "America/New_York",
    }), encoding="utf-8")
    templates = root / "themes/smoke/templates"
    templates.mkdir(parents=True)
    (templates / "index.html").write_text("<html><body>Smoke index</body></html>", encoding="utf-8")
    (templates / "page.html").write_text(
        "<html><body>{{ site.data.sample.message }} {{ page.content | safe }}</body></html>",
        encoding="utf-8",
    )
    (root / "data").mkdir()
    (root / "data/sample.yml").write_text("message: YAML data loaded\n", encoding="utf-8")
    (root / "content").mkdir()
    (root / "content/about.md").write_text(
        '---\ntitle: About\n---\n\n# Compiled site\n\n'
        '```python\ndef hello():\n    return "world"\n```\n\n'
        '```json\n{"answer": 42}\n```\n', encoding="utf-8",
    )
    run("check")
    page = (root / "_site/about/index.html").read_text(encoding="utf-8")
    for expected in ("YAML data loaded", "Compiled site", '<span class="k">def</span>', '<span class="nt">'):
        if expected not in page:
            raise RuntimeError(f"Missing rendered content or dynamically loaded lexer: {expected}")
    css = (root / "_site/assets/css/highlight.css").read_text(encoding="utf-8")
    if ".highlight" not in css:
        raise RuntimeError("Missing Pygments stylesheet")
    if not (root / "_site/sitemap.xml").is_file():
        raise RuntimeError("Missing sitemap")


def main():
    executable = Path(sys.argv[1]).resolve(strict=True)
    with tempfile.TemporaryDirectory(prefix="roci binary smoke ") as temporary:
        root = Path(temporary)
        # Copy only the deliverable; no sidecar files or source directory are available.
        copied = root / executable.name
        shutil.copy2(executable, copied)
        copied.chmod(copied.stat().st_mode | 0o111)
        smoke([str(copied)], sys.argv[2], root)
    print("Binary smoke test passed")


if __name__ == "__main__":
    main()
