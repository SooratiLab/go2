#!/usr/bin/env python3
"""Check repository Markdown for broken links and private workspace paths."""

from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path
from urllib.parse import unquote


REPOSITORY = Path(__file__).resolve().parents[1]
MARKDOWN_LINK = re.compile(r"!?\[[^]]*\]\(([^)]+)\)")
MARKDOWN_HEADING = re.compile(r"^#{1,6}\s+(.+?)\s*#*\s*$", re.MULTILINE)
MARKDOWN_NAMED_LINK = re.compile(r"\[([^]]+)\]\([^)]+\)")
HTML_TAG = re.compile(r"<[^>]+>")
HTML_ID = re.compile(
    r"<(?:a|span)\s+[^>]*\bid=[\"']([^\"']+)[\"'][^>]*>",
    re.IGNORECASE,
)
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


def repository_files() -> set[Path]:
    """Return tracked and non-ignored files that can be part of the commit."""
    result = subprocess.run(
        ["git", "ls-files", "--cached", "--others", "--exclude-standard", "-z"],
        cwd=REPOSITORY,
        check=True,
        capture_output=True,
    )
    paths = {
        (REPOSITORY / path.decode()).resolve()
        for path in result.stdout.split(b"\0")
        if path
    }
    return {path for path in paths if path.exists()}


def repository_markdown(paths: set[Path]) -> list[Path]:
    return sorted(path for path in paths if path.suffix.lower() == ".md")


def github_heading_anchors(text: str) -> set[str]:
    """Approximate GitHub's stable anchor rules for the headings used here."""
    anchors = set(HTML_ID.findall(text))
    occurrences: dict[str, int] = {}

    for match in MARKDOWN_HEADING.finditer(text):
        heading = MARKDOWN_NAMED_LINK.sub(r"\1", match.group(1))
        heading = HTML_TAG.sub("", heading).replace("`", "").lower()
        anchor = re.sub(r"[^\w\- ]", "", heading, flags=re.UNICODE)
        anchor = re.sub(r"\s+", "-", anchor.strip())
        if not anchor:
            continue

        duplicate = occurrences.get(anchor, 0)
        occurrences[anchor] = duplicate + 1
        if duplicate:
            anchor = f"{anchor}-{duplicate}"
        anchors.add(anchor)

    return anchors


def check_file(
    path: Path,
    *,
    repository: Path = REPOSITORY,
    available_paths: set[Path] | None = None,
) -> list[str]:
    repository = repository.resolve()
    relative = path.relative_to(repository)
    text = path.read_text(encoding="utf-8")
    failures = []

    for reference, reason in FORBIDDEN_REFERENCES.items():
        if reference in text:
            failures.append(f"{relative}: contains {reason}: {reference}")

    for match in MARKDOWN_LINK.finditer(text):
        reference = match.group(1).strip()
        if not reference or reference.startswith(("http://", "https://", "mailto:")):
            continue
        target, _, fragment = reference.partition("#")
        resolved = (path.parent / unquote(target)).resolve() if target else path.resolve()
        try:
            resolved.relative_to(repository)
        except ValueError:
            failures.append(f"{relative}: local link leaves repository: {target}")
            continue
        if not resolved.exists():
            failures.append(f"{relative}: missing local link target: {target}")
            continue

        # Ignored working files can exist on a maintainer's machine but will
        # disappear from a fresh clone. Non-ignored new files are included so
        # this check remains useful before a documentation change is staged.
        if available_paths is not None:
            if resolved.is_dir():
                is_available = any(
                    resolved in candidate.parents for candidate in available_paths
                )
            else:
                is_available = resolved in available_paths
            if not is_available:
                failures.append(
                    f"{relative}: local link target is ignored or unavailable to Git: {target}"
                )
                continue

        if fragment:
            anchor_path = resolved / "README.md" if resolved.is_dir() else resolved
            if anchor_path.suffix.lower() != ".md":
                continue
            anchors = github_heading_anchors(anchor_path.read_text(encoding="utf-8"))
            decoded_fragment = unquote(fragment)
            if decoded_fragment not in anchors:
                failures.append(
                    f"{relative}: missing section anchor in {target or relative}: #{decoded_fragment}"
                )

    return failures


def main() -> int:
    available_paths = repository_files()
    failures = [
        failure
        for path in repository_markdown(available_paths)
        for failure in check_file(path, available_paths=available_paths)
    ]
    if failures:
        print("\n".join(failures), file=sys.stderr)
        return 1
    print("Repository Markdown links, anchors, and workspace references are clean")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
