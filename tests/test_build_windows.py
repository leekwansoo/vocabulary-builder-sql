import sqlite3
import tempfile
import unittest
from contextlib import closing
from pathlib import Path
from unittest.mock import patch

import build_windows


class BuildWindowsTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.root = Path(self.directory.name)
        (self.root / "media").mkdir()
        (self.root / "media" / "photo.jpg").write_bytes(b"image")
        for name in build_windows.REQUIRED_DATABASES:
            with closing(sqlite3.connect(self.root / name)) as conn, conn:
                conn.execute("CREATE TABLE words (word TEXT)")
                conn.execute("INSERT INTO words VALUES ('example')")

    def test_build_copies_vocabulary_without_subscriber_data_or_credentials(self):
        (self.root / ".env").write_text("private", encoding="utf-8")
        (self.root / "subscribers.db").write_bytes(b"private")
        (self.root / "media" / ".env.local").write_text("private", encoding="utf-8")
        (self.root / "media" / "subscribers.db").write_bytes(b"private")
        (self.root / "media" / "subscribers.db-wal").write_bytes(b"private")
        (self.root / "vocabulary.txt").write_text("word", encoding="utf-8")
        output = self.root / "output"
        def fake_build(*args, **kwargs):
            (output / "VocabularyServer.exe").write_bytes(b"executable")

        with patch.object(build_windows.subprocess, "run", side_effect=fake_build) as run:
            build_windows.build_distribution(self.root, output)
        run.assert_called_once()
        self.assertEqual((output / "media" / "photo.jpg").read_bytes(), b"image")
        self.assertEqual((output / "vocabulary.txt").read_text(encoding="utf-8"), "word")
        self.assertFalse((output / ".env").exists())
        self.assertFalse((output / "subscribers.db").exists())
        self.assertFalse((output / "media" / ".env.local").exists())
        self.assertFalse((output / "media" / "subscribers.db").exists())
        self.assertFalse((output / "media" / "subscribers.db-wal").exists())
        with closing(sqlite3.connect(output / "level1_words.db")) as conn, conn:
            self.assertEqual(conn.execute("SELECT word FROM words").fetchone()[0], "example")
            conn.execute("INSERT INTO words VALUES ('new')")
        with closing(sqlite3.connect(self.root / "level1_words.db")) as conn:
            self.assertEqual(conn.execute("SELECT count(*) FROM words").fetchone()[0], 1)

    def test_existing_output_is_never_overwritten(self):
        output = self.root / "output"
        output.mkdir()
        marker = output / "keep.txt"
        marker.write_text("keep", encoding="utf-8")
        with patch.object(build_windows.subprocess, "run") as run:
            with self.assertRaises(FileExistsError):
                build_windows.build_distribution(self.root, output)
        run.assert_not_called()
        self.assertEqual(marker.read_text(encoding="utf-8"), "keep")

    def test_missing_database_does_not_create_output(self):
        (self.root / "level2_words.db").unlink()
        output = self.root / "output"
        with patch.object(build_windows.subprocess, "run") as run:
            with self.assertRaises(FileNotFoundError):
                build_windows.build_distribution(self.root, output)
        run.assert_not_called()
        self.assertFalse(output.exists())

    def test_missing_executable_is_reported(self):
        output = self.root / "output"
        with patch.object(build_windows.subprocess, "run"):
            with self.assertRaises(FileNotFoundError):
                build_windows.build_distribution(self.root, output)
        self.assertFalse((output / "media").exists())


if __name__ == "__main__":
    unittest.main()
