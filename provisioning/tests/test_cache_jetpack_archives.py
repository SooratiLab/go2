"""Tests for guarded JetPack archive caching."""

from __future__ import annotations

import contextlib
import importlib.util
import io
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch


PROJECT_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS_ROOT = PROJECT_ROOT / "scripts"
sys.path.insert(0, str(SCRIPTS_ROOT))
MODULE_PATH = SCRIPTS_ROOT / "cache_jetpack_archives.py"
SPEC = importlib.util.spec_from_file_location("cache_jetpack_archives", MODULE_PATH)
assert SPEC is not None and SPEC.loader is not None
archive_cache = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = archive_cache
SPEC.loader.exec_module(archive_cache)


class ArgumentTests(unittest.TestCase):
    def test_source_checkout_is_explicit(self) -> None:
        arguments = ["cache_jetpack_archives.py", "--release", "6.2.2"]
        with patch.object(sys, "argv", arguments):
            with contextlib.redirect_stderr(io.StringIO()):
                with self.assertRaises(SystemExit) as error:
                    archive_cache.parse_args()
        self.assertEqual(error.exception.code, 2)


class ArchiveCacheTests(unittest.TestCase):
    def test_accepts_verified_existing_archive(self) -> None:
        payload = b"known archive"
        download = {
            "filename": "archive.tbz2",
            "size_bytes": len(payload),
            "digest_algorithm": "sha1",
            "digest": archive_cache.readiness.hashlib.sha1(payload).hexdigest(),
            "url": "https://developer.download.nvidia.com/archive.tbz2",
        }
        with tempfile.TemporaryDirectory() as directory:
            cache = Path(directory)
            (cache / "archive.tbz2").write_bytes(payload)
            with contextlib.redirect_stdout(io.StringIO()):
                archive_cache.download_archive(cache, "test", download)

    def test_rejects_existing_archive_with_wrong_digest(self) -> None:
        download = {
            "filename": "archive.tbz2",
            "size_bytes": 8,
            "digest_algorithm": "sha1",
            "digest": "0" * 40,
            "url": "https://developer.download.nvidia.com/archive.tbz2",
        }
        with tempfile.TemporaryDirectory() as directory:
            cache = Path(directory)
            (cache / "archive.tbz2").write_bytes(b"modified")
            with self.assertRaisesRegex(archive_cache.CacheError, "does not match"):
                archive_cache.download_archive(cache, "test", download)

    def test_rejects_archive_path_traversal(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaisesRegex(archive_cache.CacheError, "unsafe archive filename"):
                archive_cache.archive_path(Path(directory), "../archive.tbz2")

    def test_rejects_unapproved_download_host(self) -> None:
        download = {
            "filename": "archive.tbz2",
            "size_bytes": 8,
            "digest_algorithm": "sha1",
            "digest": "0" * 40,
            "url": "https://example.com/archive.tbz2",
        }
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaisesRegex(archive_cache.CacheError, "unapproved archive URL"):
                archive_cache.download_archive(Path(directory), "test", download)


if __name__ == "__main__":
    unittest.main()
