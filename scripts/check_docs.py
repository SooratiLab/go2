#!/usr/bin/env python3
"""Check tracked Markdown for broken local links and private workspace paths."""

from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path
from urllib.parse import unquote


REPOSITORY = Path(__file__).resolve().parents[1]
MARKDOWN_LINK = re.compile(r"!?\[[^]]*\]\(([^)]+)\)")
FORBIDDEN_REFERENCES = {
    "../lidar-work-ramis": "old sibling checkout",
    "../go2-mid360-sim": "old sibling checkout",
    "../go2-provisioning": "old sibling checkout",
    "../go2-control-humble": "old sibling checkout",
    "../kei-stuff": "private workspace checkout",
    "presentation-reports": "untracked workspace directory",
    "/home/ramis": "machine-specific home path",
    "~/Documents/Projects": "machine-specific home path",
    "github.com/SooratiLab/lidar-perception": "non-public inherited repository",
    "github.com/SooratiLab/ros2-go2": "non-public inherited repository",
}


def tracked_markdown() -> list[Path]:
    result = subprocess.run(
        ["git", "ls-files", "-z", "*.md"],
        cwd=REPOSITORY,
        check=True,
        capture_output=True,
    )
    return [
        REPOSITORY / path.decode()
        for path in result.stdout.split(b"\0")
        if path
    ]


def check_file(path: Path) -> list[str]:
    relative = path.relative_to(REPOSITORY)
    text = path.read_text(encoding="utf-8")
    failures = []

    for reference, reason in FORBIDDEN_REFERENCES.items():
        if reference in text:
            failures.append(f"{relative}: contains {reason}: {reference}")

    for match in MARKDOWN_LINK.finditer(text):
        target = match.group(1).strip().split("#", 1)[0]
        if not target or target.startswith(("http://", "https://", "mailto:")):
            continue
        resolved = (path.parent / unquote(target)).resolve()
        try:
            resolved.relative_to(REPOSITORY)
        except ValueError:
            failures.append(f"{relative}: local link leaves repository: {target}")
            continue
        if not resolved.exists():
            failures.append(f"{relative}: missing local link target: {target}")

    return failures


def main() -> int:
    failures = [
        failure
        for path in tracked_markdown()
        for failure in check_file(path)
    ]
    if failures:
        print("\n".join(failures), file=sys.stderr)
        return 1
    print("Tracked Markdown links and workspace references are clean")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
