import tempfile
import unittest
from pathlib import Path

from sim.session_io import ensure_session_dir


class SessionDirectoryTest(unittest.TestCase):
    def test_existing_export_requires_explicit_overwrite(self):
        with tempfile.TemporaryDirectory() as tmp:
            session = Path(tmp)
            pcd_dir = Path(ensure_session_dir(session))
            old_frame = pcd_dir / 'frame_000000.pcd'
            old_frame.write_bytes(b'old')

            with self.assertRaises(FileExistsError):
                ensure_session_dir(session)

            ensure_session_dir(session, overwrite=True)
            self.assertFalse(old_frame.exists())

    def test_overwrite_preserves_unmanaged_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            session = Path(tmp)
            pcd_dir = Path(ensure_session_dir(session))
            (pcd_dir / 'frame_000000.pcd').write_bytes(b'old')
            note = session / 'operator-note.txt'
            note.write_text('keep')

            ensure_session_dir(session, overwrite=True)

            self.assertEqual('keep', note.read_text())


if __name__ == '__main__':
    unittest.main()
