import importlib.util
import tempfile
import unittest
from pathlib import Path


SCRIPT_PATH = Path(__file__).parents[1] / "check_docs.py"
SPEC = importlib.util.spec_from_file_location("check_docs", SCRIPT_PATH)
check_docs = importlib.util.module_from_spec(SPEC)
assert SPEC.loader is not None
SPEC.loader.exec_module(check_docs)


class CheckDocsTests(unittest.TestCase):
    def test_accepts_available_target_and_heading_anchor(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            source = root / "README.md"
            target = root / "docs" / "guide.md"
            target.parent.mkdir()
            source.write_text("[Start](docs/guide.md#first-run)\n", encoding="utf-8")
            target.write_text("# Guide\n\n## First run\n", encoding="utf-8")

            failures = check_docs.check_file(
                source,
                repository=root,
                available_paths={source.resolve(), target.resolve()},
            )

            self.assertEqual(failures, [])

    def test_rejects_missing_anchor(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            source = root / "README.md"
            target = root / "guide.md"
            source.write_text("[Start](guide.md#missing)\n", encoding="utf-8")
            target.write_text("# Guide\n", encoding="utf-8")

            failures = check_docs.check_file(
                source,
                repository=root,
                available_paths={source.resolve(), target.resolve()},
            )

            self.assertEqual(len(failures), 1)
            self.assertIn("missing section anchor", failures[0])

    def test_rejects_existing_file_that_git_cannot_include(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            source = root / "README.md"
            private = root / "private.md"
            source.write_text("[Private](private.md)\n", encoding="utf-8")
            private.write_text("# Private\n", encoding="utf-8")

            failures = check_docs.check_file(
                source,
                repository=root,
                available_paths={source.resolve()},
            )

            self.assertEqual(len(failures), 1)
            self.assertIn("ignored or unavailable to Git", failures[0])

    def test_duplicate_headings_follow_github_suffixes(self) -> None:
        anchors = check_docs.github_heading_anchors(
            "# Results\n\n## ROS 2 / Docker\n\n## ROS 2 / Docker\n"
        )

        self.assertEqual(anchors, {"results", "ros-2-docker", "ros-2-docker-1"})


if __name__ == "__main__":
    unittest.main()
