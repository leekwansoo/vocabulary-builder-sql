import unittest
from html.parser import HTMLParser

from word_widget import create_word_widget


class Elements(HTMLParser):
    def __init__(self):
        super().__init__()
        self.tags = []

    def handle_starttag(self, tag, attrs):
        self.tags.append((tag, dict(attrs)))


def elements(html):
    parser = Elements()
    parser.feed(html)
    return parser.tags


class WordWidgetTests(unittest.TestCase):
    def test_text_is_escaped_and_edit_button_reflects_level(self):
        entry = {
            "word": '<script>alert("word")</script>',
            "meaning": "<img src=x onerror=alert(1)>",
            "phrase": "one & two",
            "expressions": ["<b>example</b>", "second"],
        }
        html = create_word_widget(entry, current_level=1)
        tags = elements(html)
        self.assertNotIn("script", [tag for tag, _ in tags])
        self.assertNotIn("img", [tag for tag, _ in tags])
        self.assertIn("&lt;script&gt;", html)
        self.assertIn("one &amp; two", html)
        self.assertIn("&lt;b&gt;example&lt;/b&gt;", html)
        self.assertTrue(any("data-widget-edit" in attrs for _, attrs in tags))
        for level in ("learned", "mailed"):
            self.assertNotIn("data-widget-edit", create_word_widget(entry, current_level=level))
        self.assertNotIn("data-widget-edit", create_word_widget(entry, editable_expressions=False))

    def test_media_urls_are_safe_and_preserve_supported_formats(self):
        for media, tag in (
            ("media/my image.png", "img"),
            ("media\\clip.mp4", "video"),
            ("https://example.com/audio.wav?version=1", "audio"),
            ("https://example.com/page", "a"),
        ):
            with self.subTest(media=media):
                tags = elements(create_word_widget({"word": "test", "media": media}))
                self.assertIn(tag, [name for name, _ in tags])
        image = elements(create_word_widget({"word": "test", "media": "media/my image.png"}))
        self.assertEqual(next(attrs["src"] for tag, attrs in image if tag == "img"),
                         "/media/my%20image.png")
        image = elements(create_word_widget({"word": "test", "media": "media/photo#1.png"}))
        self.assertEqual(next(attrs["src"] for tag, attrs in image if tag == "img"),
                         "/media/photo%231.png")
        for media in ("javascript:alert(1)", "media/../secret.png", "//example.com/a.png"):
            with self.subTest(media=media):
                html = create_word_widget({"word": "test", "media": media})
                self.assertIn("Unsupported media location", html)
                self.assertFalse(any(tag in ("img", "video", "audio", "a") for tag, _ in elements(html)))

    def test_google_drive_video_has_a_fallback_link(self):
        tags = elements(create_word_widget({
            "word": "test", "media": "https://drive.google.com/file/d/abc123/view"
        }))
        video = next(attrs for tag, attrs in tags if tag == "video")
        self.assertEqual(video["src"], "https://drive.google.com/uc?export=download&id=abc123")
        self.assertTrue(any(tag == "a" for tag, _ in tags))


if __name__ == "__main__":
    unittest.main()
