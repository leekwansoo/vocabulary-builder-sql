import asyncio
import base64
import json
import sqlite3
import tempfile
import unittest
from contextlib import closing
from pathlib import Path
from unittest.mock import patch

import main


def get(path):
    async def request():
        messages = []

        async def receive():
            return {"type": "http.request", "body": b"", "more_body": False}

        async def send(message):
            messages.append(message)

        await main.app(
            {
                "type": "http",
                "asgi": {"version": "3.0"},
                "http_version": "1.1",
                "method": "GET",
                "scheme": "http",
                "path": path,
                "raw_path": path.encode(),
                "query_string": b"",
                "headers": [],
                "server": ("localhost", 80),
                "client": ("127.0.0.1", 12345),
            },
            receive,
            send,
        )
        return messages[0]["status"], json.loads(messages[1]["body"])

    return asyncio.run(request())


def post(path, payload):
    async def request():
        messages = []
        body = json.dumps(payload).encode()

        async def receive():
            return {"type": "http.request", "body": body, "more_body": False}

        async def send(message):
            messages.append(message)

        await main.app(
            {
                "type": "http",
                "asgi": {"version": "3.0"},
                "http_version": "1.1",
                "method": "POST",
                "scheme": "http",
                "path": path,
                "raw_path": path.encode(),
                "query_string": b"",
                "headers": [(b"content-type", b"application/json")],
                "server": ("localhost", 80),
                "client": ("127.0.0.1", 12345),
            },
            receive,
            send,
        )
        return messages[0]["status"], json.loads(messages[1]["body"])

    return asyncio.run(request())


class GetAllWordsTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.root = Path(self.directory.name)
        self.root_patch = patch.object(main, "PROJECT_ROOT", self.root)
        self.root_patch.start()

    def tearDown(self):
        self.root_patch.stop()
        self.directory.cleanup()

    def create_database(self, level, rows):
        with closing(sqlite3.connect(self.root / f"level{level}_words.db")) as conn, conn:
            for category, word in rows:
                table = '"' + category.replace('"', '""') + '"'
                conn.execute(
                    f"CREATE TABLE {table} "
                    "(id INTEGER PRIMARY KEY, word TEXT, meaning TEXT, "
                    "phrase TEXT, expressions TEXT, media TEXT)"
                )
                conn.execute(
                    f"INSERT INTO {table} VALUES (?, ?, ?, ?, ?, ?)",
                    (1, word, "meaning", "phrase", '["example"]', "image.jpg"),
                )

    def test_numeric_levels_load_all_categories_from_the_selected_database(self):
        self.create_database(1, [("General", "first"), ('a "quoted" category', "second")])
        self.create_database(2, [("science", "third")])
        self.create_database(3, [])

        status, response = get("/get_all_words/1")
        self.assertEqual(status, 200)
        words = response["words"]
        self.assertEqual({word["word"] for word in words}, {"first", "second"})
        quoted = next(word for word in words if word["word"] == "second")
        self.assertEqual(quoted["category"], 'a "quoted" category')
        self.assertEqual(quoted["expressions"], ["example"])
        self.assertEqual(quoted["media"], "image.jpg")
        self.assertEqual(get("/get_all_words/2")[1]["words"][0]["word"], "third")
        self.assertEqual(get("/get_all_words/3")[1], {"words": []})

    def test_widget_endpoint_preserves_entries_and_hides_edit_for_learned(self):
        self.create_database(1, [("General", "first")])
        entry = get("/get_all_words/1")[1]["words"][0]
        status, response = get("/api/word-widgets/1")
        self.assertEqual(status, 200)
        self.assertEqual(response["words"][0]["entry"], entry)
        self.assertIn("data-widget-edit", response["words"][0]["html"])
        with patch.object(main, "read_stored_word_entries", return_value=[entry]):
            status, response = get("/api/word-widgets/learned")
        self.assertEqual(status, 200)
        self.assertNotIn("data-widget-edit", response["words"][0]["html"])

    def test_learned_and_mailed_use_their_own_files(self):
        for name in ("learned", "mailed"):
            entries = [{"word": name, "category": "general", "expressions": ["example"]}]
            (self.root / f"{name}.json").write_text(json.dumps(entries), encoding="utf-8")
            self.assertEqual(get(f"/get_all_words/{name}")[1], {"words": entries})

    def test_missing_database_does_not_create_an_empty_one(self):
        with self.assertRaises(FileNotFoundError):
            get("/get_all_words/1")
        self.assertFalse((self.root / "level1_words.db").exists())

    def test_invalid_level_is_rejected(self):
        self.assertEqual(get("/get_all_words/4")[0], 422)

    def test_mailer_lists_selected_level_and_previews_level_one(self):
        self.create_database(1, [("General", "first"), ("science", "second")])
        self.create_database(2, [("travel", "third")])
        with patch.object(main, "read_mailed_entries", return_value=[{"word": "sent"}]):
            status, response = get("/api/mailer/words/2")
            self.assertEqual(status, 200)
            self.assertEqual([word["word"] for word in response["words"]], ["third"])
            self.assertEqual(response["mailed"], ["sent"])
            status, response = get("/api/mailer/preview")
            self.assertEqual(status, 200)
            self.assertEqual({word["word"] for word in response["words"]}, {"first", "second"})

    def test_select_mail_word_uses_selected_level(self):
        self.create_database(1, [("General", "first")])
        self.create_database(2, [("travel", "third")])
        with patch.object(main, "read_mailed_entries", return_value=[]), \
             patch.object(main, "save_mailed_words_to_file") as save:
            result = main.select_mail_word(main.MailWordSelection(level="2", word="third"))
        self.assertEqual(result["message"], "Word copied to mailed words.")
        self.assertEqual(save.call_args.args[0][0]["category"], "travel")
        self.assertEqual(save.call_args.args[0][0]["word"], "third")

    def test_add_word_appears_in_selected_level_with_form_response(self):
        for level in (1, 2, 3):
            self.create_database(level, [])
        for level in (1, 2, 3):
            with self.subTest(level=level):
                status, response = post("/add_word", {
                    "word": f"example{level}", "meaning": "meaning",
                    "expressions": [" one ", "", "two"],
                    "phrase": "phrase", "media": "", "category": "science",
                    "difficulty": level, "original_level": None,
                })
                self.assertEqual(status, 200)
                self.assertIn("message", response)
                words = get(f"/get_all_words/{level}")[1]["words"]
                self.assertEqual([word["word"] for word in words], [f"example{level}"])
                self.assertEqual(words[0]["expressions"], ["one", "two"])
        self.assertFalse((self.root / "vocabulary.db").exists())

    def test_add_word_with_upload_saves_file_and_media_reference(self):
        self.create_database(2, [])
        (self.root / "media").mkdir()
        status, response = post("/add_word", {
            "word": "photo", "meaning": "picture", "category": "general",
            "difficulty": 2, "media": "media/photo.png",
            "upload": {"name": "photo.png", "content": base64.b64encode(b"photo").decode()},
        })
        self.assertEqual(status, 200)
        self.assertIn("message", response)
        self.assertEqual((self.root / "media" / "photo.png").read_bytes(), b"photo")
        self.assertEqual(get("/get_all_words/2")[1]["words"][0]["media"], "media/photo.png")

    def test_level_with_legacy_video_column_retains_old_and_new_media(self):
        with closing(sqlite3.connect(self.root / "level2_words.db")) as conn, conn:
            conn.execute(
                "CREATE TABLE science (id INTEGER PRIMARY KEY, word TEXT, meaning TEXT, "
                "phrase TEXT, expressions TEXT, video TEXT)"
            )
            conn.execute("INSERT INTO science VALUES (1, 'old', '', '', '[]', 'old.mp4')")
        status, _ = post("/add_word", {
            "word": "new", "meaning": "meaning", "category": "science",
            "difficulty": 2, "media": "new.mp4",
        })
        self.assertEqual(status, 200)
        words = get("/get_all_words/2")[1]["words"]
        self.assertEqual({word["word"]: word["media"] for word in words},
                         {"old": "old.mp4", "new": "new.mp4"})
        status, _ = post("/add_word", {
            "word": "old", "meaning": "updated", "category": "science",
            "original_level": 2, "media": "",
        })
        self.assertEqual(status, 200)
        words = get("/get_all_words/2")[1]["words"]
        self.assertEqual(next(word for word in words if word["word"] == "old")["media"], "")

    def test_edit_updates_original_level_instead_of_selected_difficulty(self):
        self.create_database(1, [])
        self.create_database(2, [("General", "existing")])
        status, response = post("/add_word", {
            "word": "existing", "meaning": "updated", "category": "general",
            "difficulty": 1, "original_level": 2,
        })
        self.assertEqual(status, 200)
        self.assertIn("message", response)
        self.assertEqual(get("/get_all_words/2")[1]["words"][0]["meaning"], "updated")
        self.assertEqual(get("/get_all_words/1")[1]["words"], [])

    def test_invalid_upload_or_existing_file_does_not_save_word(self):
        self.create_database(1, [])
        (self.root / "media").mkdir()
        existing = self.root / "media" / "photo.jpg"
        existing.write_bytes(b"existing")
        for name, content, expected in (
            ("../photo.jpg", "cGhvdG8=", 400),
            ("photo.png", "not-base64", 400),
            ("photo.jpg", "cGhvdG8=", 409),
        ):
            with self.subTest(name=name):
                status, _ = post("/add_word", {
                    "word": "test", "meaning": "test", "difficulty": 1,
                    "upload": {"name": name, "content": content},
                })
                self.assertEqual(status, expected)
        self.assertEqual(existing.read_bytes(), b"existing")
        self.assertEqual(get("/get_all_words/1")[1]["words"], [])

    def test_missing_database_and_missing_edit_are_not_created(self):
        payload = {"word": "missing", "meaning": "meaning", "difficulty": 2}
        self.assertEqual(post("/add_word", payload)[0], 500)
        self.assertFalse((self.root / "level2_words.db").exists())
        self.create_database(2, [])
        self.assertEqual(post("/add_word", {**payload, "original_level": 2})[0], 404)
        self.assertEqual(get("/get_all_words/2")[1]["words"], [])

    def test_adding_duplicate_does_not_overwrite_existing_word(self):
        self.create_database(1, [("General", "existing")])
        status, response = post("/add_word", {
            "word": "existing", "meaning": "replacement", "difficulty": 1,
        })
        self.assertEqual(status, 409)
        self.assertIn("already exists", response["detail"])
        self.assertEqual(get("/get_all_words/1")[1]["words"][0]["meaning"], "meaning")

    def test_failed_database_save_removes_new_upload(self):
        self.create_database(1, [])
        (self.root / "media").mkdir()
        with patch.object(main, "save_word_to_db", side_effect=sqlite3.OperationalError("save failed")):
            with self.assertRaisesRegex(sqlite3.OperationalError, "save failed"):
                post("/add_word", {
                    "word": "test", "meaning": "test", "difficulty": 1,
                    "upload": {"name": "photo.jpg", "content": "cGhvdG8="},
                })
        self.assertFalse((self.root / "media" / "photo.jpg").exists())


if __name__ == "__main__":
    unittest.main()
