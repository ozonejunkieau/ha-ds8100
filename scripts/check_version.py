#!/usr/bin/env python3
"""Check that version numbers are valid SemVer and agree across files.

    scripts/check_version.py               check the working tree
    scripts/check_version.py --tag v1.2.3  also check it is ready to release
    scripts/check_version.py --tag v1.2.3 --ref <commit>   read files from git
    scripts/check_version.py --notes       print the newest release's changelog
"""
from __future__ import annotations

import argparse
import json
import pathlib
import re
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
MANIFEST = "custom_components/ds8100/manifest.json"
READMES = ("README.md", "custom_components/ds8100/README.md")

# From https://semver.org
SEMVER = re.compile(
    r"(0|[1-9]\d*)\.(0|[1-9]\d*)\.(0|[1-9]\d*)"
    r"(?:-((?:0|[1-9]\d*|\d*[a-zA-Z-][0-9a-zA-Z-]*)"
    r"(?:\.(?:0|[1-9]\d*|\d*[a-zA-Z-][0-9a-zA-Z-]*))*))?"
    r"(?:\+([0-9a-zA-Z-]+(?:\.[0-9a-zA-Z-]+)*))?"
)
HEADING = re.compile(r"^## \[(?P<version>[^\]]+)\](?P<rest>.*)$", re.MULTILINE)


def read(path: str, ref: str | None) -> str:
    """Read a file from the working tree or a commit."""
    if ref is None:
        return (ROOT / path).read_text(encoding="utf-8")
    return subprocess.run(
        ["git", "show", f"{ref}:{path}"],
        cwd=ROOT, check=True, capture_output=True, encoding="utf-8",
    ).stdout


def changelog_sections(text: str) -> list[tuple[str, str, str]]:
    """Return (version, rest of heading, body) for each section."""
    matches = list(HEADING.finditer(text))
    ends = [m.start() for m in matches[1:]] + [len(text)]
    return [
        (m["version"], m["rest"], text[m.end() : end].strip())
        for m, end in zip(matches, ends)
    ]


def check(tag: str | None, ref: str | None) -> list[str]:
    """Return a list of problems."""
    errors = []
    version = json.loads(read(MANIFEST, ref))["version"]
    if not SEMVER.fullmatch(version):
        errors.append(f"{MANIFEST}: {version!r} is not a SemVer version")

    sections = changelog_sections(read("CHANGELOG.md", ref))
    releases = [s for s in sections if s[0] != "Unreleased"]
    for number, rest, _ in releases:
        if not SEMVER.fullmatch(number):
            errors.append(f"CHANGELOG.md: {number!r} is not a SemVer version")
        if not re.fullmatch(r" - \d{4}-\d{2}-\d{2}", rest):
            errors.append(f"CHANGELOG.md: [{number}] needs a date: - YYYY-MM-DD")
    newest = releases[0][0] if releases else None
    if newest != version:
        errors.append(
            f"CHANGELOG.md: newest release is {newest}, but {MANIFEST} has {version}"
        )

    minimum = json.loads(read("hacs.json", ref))["homeassistant"]
    wanted = f"Home Assistant {'.'.join(minimum.split('.')[:2])} or later"
    for path in READMES:
        if wanted not in read(path, ref):
            errors.append(f"{path}: should say {wanted!r}, to match hacs.json")

    if tag is not None:
        if tag != f"v{version}":
            errors.append(f"tag {tag} should be v{version}, to match {MANIFEST}")
        if any(name == "Unreleased" and body for name, _, body in sections):
            errors.append("CHANGELOG.md: move the Unreleased notes into the release")
        if releases and not releases[0][2]:
            errors.append(f"CHANGELOG.md: [{newest}] has no notes")
    return errors


def main() -> int:
    """Run the checks."""
    parser = argparse.ArgumentParser(description="Check version numbers.")
    parser.add_argument("--tag", help="release tag, e.g. v1.2.3")
    parser.add_argument("--ref", help="read files from this commit")
    parser.add_argument("--notes", action="store_true", help="print release notes")
    args = parser.parse_args()

    if args.notes:
        sections = changelog_sections(read("CHANGELOG.md", args.ref))
        print(next(body for name, _, body in sections if name != "Unreleased"))
        return 0

    errors = check(args.tag, args.ref)
    for error in errors:
        print(f"error: {error}", file=sys.stderr)
    if not errors:
        print("Versions OK")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
