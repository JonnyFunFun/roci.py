"""Check release versions without importing or executing application code."""

import ast
import json
import os
from pathlib import Path
import subprocess
import sys

from packaging.version import InvalidVersion, Version


def read_version(source):
    tree = ast.parse(source)
    values = []
    for node in tree.body:
        targets = node.targets if isinstance(node, ast.Assign) else (
            [node.target] if isinstance(node, ast.AnnAssign) else []
        )
        if any(isinstance(target, ast.Name) and target.id == "__version__" for target in targets):
            values.append(ast.literal_eval(node.value))
    if len(values) != 1 or not isinstance(values[0], str):
        raise ValueError("roci.py must define exactly one literal string __version__")
    value = values[0]
    try:
        parsed = Version(value)
    except InvalidVersion as exc:
        raise ValueError(f"Invalid release version: {value!r}") from exc
    if str(parsed) != value:
        raise ValueError(f"Use the canonical version {str(parsed)!r}, rather than {value!r}")
    return value


def git(*args):
    return subprocess.check_output(["git", *args], text=True).strip()


def version_at(revision):
    return read_version(git("show", f"{revision}:roci.py"))


def check_change(current, previous):
    if Version(current) == Version(previous):
        raise ValueError(
            f"roci.__version__ is still {previous}. Change it on develop before merging into master."
        )


def check_event(event_name, event, ref):
    if event_name == "pull_request":
        if event["pull_request"]["base"]["ref"] != "master":
            raise ValueError("Version checks must target master")
        head = event["pull_request"]["head"]["sha"]
        base = event["pull_request"]["base"]["sha"]
    elif event_name == "push" and ref == "refs/heads/master":
        head, base = event["after"], event["before"]
    elif event_name == "workflow_dispatch" and ref == "refs/heads/master":
        # Manual runs retry an existing release; they do not introduce a change.
        head, base = git("rev-parse", "HEAD"), None
    else:
        raise ValueError("Releases and manual retries must run on master")

    current = version_at(head)
    if base and set(base) != {"0"}:
        check_change(current, version_at(base))
    elif base:
        print("Initial master push: establishing the release version.")

    tag = f"v{current}"
    existing = subprocess.run(
        ["git", "rev-parse", "--verify", f"refs/tags/{tag}^{{commit}}"],
        capture_output=True, text=True,
    )
    if existing.returncode == 0 and existing.stdout.strip() != head:
        raise ValueError(f"{tag} already belongs to another commit. Choose a new version.")
    return current


def main():
    try:
        event = json.loads(Path(os.environ["GITHUB_EVENT_PATH"]).read_text(encoding="utf-8"))
        version = check_event(os.environ["GITHUB_EVENT_NAME"], event, os.environ["GITHUB_REF"])
        print(f"Release version: {version}")
        if os.environ.get("GITHUB_OUTPUT"):
            with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as output:
                output.write(f"version={version}\n")
                output.write(f"prerelease={str(Version(version).is_prerelease).lower()}\n")
        return 0
    except (ValueError, SyntaxError, subprocess.CalledProcessError) as exc:
        print(f"Version check failed: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
