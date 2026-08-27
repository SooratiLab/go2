import csv
import importlib.util
import sqlite3
import tempfile
import unittest
from pathlib import Path


SCRIPT_PATH = Path(__file__).parents[1] / "catalog_data_archive.py"
SPEC = importlib.util.spec_from_file_location("catalog_data_archive", SCRIPT_PATH)
catalog_data_archive = importlib.util.module_from_spec(SPEC)
assert SPEC.loader is not None
SPEC.loader.exec_module(catalog_data_archive)


class CatalogDataArchiveTests(unittest.TestCase):
    def make_archive(self, root: Path) -> None:
        (root / "README.md").write_text("# Test archive\n", encoding="utf-8")
        payload = root / "data" / "session"
        payload.mkdir(parents=True)
        (payload / "notes.txt").write_text("preserve me\n", encoding="utf-8")

        database = sqlite3.connect(payload / "recording.db3")
        database.executescript(
            """
            CREATE TABLE topics(
                id INTEGER PRIMARY KEY,
                name TEXT,
                type TEXT,
                serialization_format TEXT
            );
            CREATE TABLE messages(
                id INTEGER PRIMARY KEY,
                topic_id INTEGER,
                timestamp INTEGER,
                data BLOB
            );
            INSERT INTO topics VALUES (1, '/points', 'sensor_msgs/msg/PointCloud2', 'cdr');
            INSERT INTO messages VALUES (1, 1, 100, X'00');
            INSERT INTO messages VALUES (2, 1, 200, X'01');
            """
        )
        database.commit()
        database.close()

    def test_catalog_and_verify_archive(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            self.make_archive(root)

            catalog_data_archive.catalog(root)
            catalog_data_archive.verify(root)

            with (root / "rosbags.csv").open(newline="", encoding="utf-8") as stream:
                rows = list(csv.DictReader(stream))
            self.assertEqual(rows[0]["topic"], "/points")
            self.assertEqual(rows[0]["message_count"], "2")
            self.assertEqual(rows[0]["sqlite_integrity"], "ok")

    def test_verify_rejects_changed_or_unlisted_files(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            self.make_archive(root)
            catalog_data_archive.catalog(root)

            (root / "data" / "session" / "notes.txt").write_text(
                "changed\n", encoding="utf-8"
            )
            with self.assertRaisesRegex(ValueError, "checksum mismatch"):
                catalog_data_archive.verify(root)

            catalog_data_archive.catalog(root)
            (root / "unexpected.txt").write_text("new\n", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "unlisted"):
                catalog_data_archive.verify(root)


if __name__ == "__main__":
    unittest.main()
