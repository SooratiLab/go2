"""Tests for the non-mutating JetPack source readiness checks."""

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
MODULE_PATH = PROJECT_ROOT / "scripts" / "check_jetpack_readiness.py"
SPEC = importlib.util.spec_from_file_location("check_jetpack_readiness", MODULE_PATH)
assert SPEC is not None and SPEC.loader is not None
readiness = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = readiness
SPEC.loader.exec_module(readiness)


class ArgumentTests(unittest.TestCase):
    def test_source_checkout_is_explicit(self) -> None:
        arguments = [
            "check_jetpack_readiness.py",
            "--dog",
            "dog2",
            "--release",
            "6.2.2",
        ]
        with patch.object(sys, "argv", arguments):
            with contextlib.redirect_stderr(io.StringIO()):
                with self.assertRaises(SystemExit) as error:
                    readiness.parse_args()
        self.assertEqual(error.exception.code, 2)


class ManifestTests(unittest.TestCase):
    def test_current_manifest_loads(self) -> None:
        manifest = readiness.load_manifest("6.2.2")
        self.assertEqual(manifest["release"]["l4t"], "36.5.0")
        self.assertEqual(manifest["policy"]["allowed_dogs"], ["dog2"])
        self.assertFalse(manifest["policy"]["allow_super_mode"])
        self.assertTrue(manifest["policy"]["allow_bsp_init"])
        self.assertTrue(manifest["policy"]["require_verified_archives"])
        self.assertTrue(all(item["digest_algorithm"] == "sha1" for item in manifest["downloads"].values()))

    def test_release_name_cannot_select_another_path(self) -> None:
        with self.assertRaisesRegex(readiness.ReadinessError, "invalid release"):
            readiness.load_manifest("../../tmp/example")

    def test_manifest_hashes_are_sha256(self) -> None:
        manifest = readiness.load_manifest("6.2.2")
        for digest in manifest["files"].values():
            self.assertRegex(digest, r"^[0-9a-f]{64}$")

    def test_download_hashes_are_pinned(self) -> None:
        manifest = readiness.load_manifest("6.2.2")
        for download in manifest["downloads"].values():
            self.assertRegex(download["digest"], r"^[0-9a-f]{40}$")
            self.assertIn("r36_Release_v5.0", download["digest_source"])


class SourceFileTests(unittest.TestCase):
    def test_accepts_matching_hash(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory)
            (source / "payload").write_bytes(b"known content")
            expected = readiness.hashlib.sha256(b"known content").hexdigest()
            results = readiness.check_files(source, {"payload": expected})
        self.assertTrue(results[0].passed)

    def test_rejects_modified_file(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory)
            (source / "payload").write_bytes(b"modified")
            results = readiness.check_files(source, {"payload": "0" * 64})
        self.assertFalse(results[0].passed)
        self.assertIn("hash mismatch", results[0].detail)

    def test_rejects_manifest_path_traversal(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaisesRegex(readiness.ReadinessError, "unsafe manifest path"):
                readiness.check_files(Path(directory), {"../payload": "0" * 64})

    def test_parses_literal_environment_without_shell(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            environment = Path(directory) / "version.env"
            environment.write_text(
                'JP_VER="6.2.2"\nEMPTY=""\nIGNORED=$(touch /tmp/not-run)\n',
                encoding="utf-8",
            )
            values = readiness.parse_environment(environment)
        self.assertEqual(values["JP_VER"], "6.2.2")
        self.assertEqual(values["EMPTY"], "")
        self.assertNotIn("IGNORED", values)


if __name__ == "__main__":
    unittest.main()
