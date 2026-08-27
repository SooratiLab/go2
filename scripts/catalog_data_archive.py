#!/usr/bin/env python3
"""Create or verify checksums and ROS bag metadata for a handover archive."""

from __future__ import annotations

import argparse
import csv
import hashlib
import sqlite3
import sys
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import quote


MANIFEST_NAME = "MANIFEST.sha256"
INVENTORY_NAME = "inventory.csv"
ROSBAGS_NAME = "rosbags.csv"
ARCHIVE_METADATA = {"README.md", MANIFEST_NAME, INVENTORY_NAME, ROSBAGS_NAME}


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def archive_files(root: Path, *, include_generated: bool) -> list[Path]:
    files: list[Path] = []
    for path in root.rglob("*"):
        if path.is_symlink():
            relative = path.relative_to(root)
            raise ValueError(f"archive must not contain symlinks: {relative}")
        if not path.is_file():
            continue
        relative = path.relative_to(root)
        if "\n" in relative.as_posix():
            raise ValueError(f"archive path contains a newline: {relative!s}")
        if not include_generated and relative.as_posix() in ARCHIVE_METADATA:
            continue
        if relative.as_posix() == MANIFEST_NAME:
            continue
        files.append(path)
    return sorted(files, key=lambda item: item.relative_to(root).as_posix())


def write_inventory(root: Path, files: list[Path]) -> None:
    with (root / INVENTORY_NAME).open("w", encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream, lineterminator="\n")
        writer.writerow(("path", "size_bytes", "modified_utc", "sha256"))
        for path in files:
            stat = path.stat()
            modified = datetime.fromtimestamp(stat.st_mtime, timezone.utc).isoformat()
            writer.writerow(
                (
                    path.relative_to(root).as_posix(),
                    stat.st_size,
                    modified,
                    sha256_file(path),
                )
            )


def bag_rows(root: Path, path: Path) -> list[tuple[object, ...]]:
    # Immutable mode prevents SQLite from creating WAL/SHM files beside research
    # data while still allowing integrity and topic checks on a copied bag.
    uri = f"file:{quote(str(path.resolve()))}?mode=ro&immutable=1"
    with sqlite3.connect(uri, uri=True) as database:
        integrity = database.execute("PRAGMA quick_check").fetchone()[0]
        tables = {
            row[0]
            for row in database.execute(
                "SELECT name FROM sqlite_master WHERE type = 'table'"
            )
        }
        relative = path.relative_to(root).as_posix()
        if not {"topics", "messages"}.issubset(tables):
            return [(relative, integrity, "", "", "", 0, "", "")]
        rows = database.execute(
            """
            SELECT topics.name,
                   topics.type,
                   topics.serialization_format,
                   COUNT(messages.id),
                   MIN(messages.timestamp),
                   MAX(messages.timestamp)
              FROM topics
              LEFT JOIN messages ON messages.topic_id = topics.id
             GROUP BY topics.id, topics.name, topics.type, topics.serialization_format
             ORDER BY topics.name
            """
        ).fetchall()
        return [(relative, integrity, *row) for row in rows]


def write_rosbag_catalog(root: Path, files: list[Path]) -> None:
    with (root / ROSBAGS_NAME).open("w", encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream, lineterminator="\n")
        writer.writerow(
            (
                "bag_path",
                "sqlite_integrity",
                "topic",
                "type",
                "serialization_format",
                "message_count",
                "first_timestamp_ns",
                "last_timestamp_ns",
            )
        )
        for path in files:
            if path.suffix == ".db3":
                writer.writerows(bag_rows(root, path))


def write_manifest(root: Path) -> None:
    files = archive_files(root, include_generated=True)
    with (root / MANIFEST_NAME).open("w", encoding="utf-8", newline="\n") as stream:
        for path in files:
            relative = path.relative_to(root).as_posix()
            stream.write(f"{sha256_file(path)}  {relative}\n")


def catalog(root: Path) -> None:
    if not (root / "README.md").is_file():
        raise ValueError("archive root must contain README.md before cataloguing")
    payload = archive_files(root, include_generated=False)
    write_inventory(root, payload)
    write_rosbag_catalog(root, payload)
    write_manifest(root)


def verify(root: Path) -> None:
    manifest = root / MANIFEST_NAME
    if not manifest.is_file():
        raise ValueError(f"missing {MANIFEST_NAME}")

    expected: dict[str, str] = {}
    lines = manifest.read_text(encoding="utf-8").splitlines()
    for line_number, line in enumerate(lines, 1):
        digest, separator, relative_text = line.partition("  ")
        if (
            not separator
            or len(digest) != 64
            or any(character not in "0123456789abcdef" for character in digest)
        ):
            raise ValueError(f"invalid manifest line {line_number}")
        relative = Path(relative_text)
        if relative.is_absolute() or ".." in relative.parts:
            raise ValueError(f"unsafe manifest path on line {line_number}")
        if relative.as_posix() in expected:
            raise ValueError(f"duplicate manifest path on line {line_number}")
        expected[relative.as_posix()] = digest

    actual_files = archive_files(root, include_generated=True)
    actual = {path.relative_to(root).as_posix(): path for path in actual_files}
    missing = sorted(set(expected) - set(actual))
    extra = sorted(set(actual) - set(expected))
    changed = sorted(
        relative
        for relative, path in actual.items()
        if relative in expected and sha256_file(path) != expected[relative]
    )
    if missing or extra or changed:
        details = []
        if missing:
            details.append(f"missing: {', '.join(missing)}")
        if extra:
            details.append(f"unlisted: {', '.join(extra)}")
        if changed:
            details.append(f"checksum mismatch: {', '.join(changed)}")
        raise ValueError("; ".join(details))


def parse_args(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "archive", type=Path, help="archive root containing README.md"
    )
    parser.add_argument(
        "--verify",
        action="store_true",
        help="verify the existing manifest instead of regenerating catalogues",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(sys.argv[1:] if argv is None else argv)
    root = args.archive.resolve()
    try:
        if not root.is_dir():
            raise ValueError(f"archive directory does not exist: {root}")
        if args.verify:
            verify(root)
        else:
            catalog(root)
    except (OSError, sqlite3.DatabaseError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
