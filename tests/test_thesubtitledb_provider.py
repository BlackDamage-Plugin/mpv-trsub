import os
import sys
import unittest
from unittest.mock import patch

BACKEND = os.path.join(os.path.dirname(os.path.dirname(__file__)), "scripts", "trsub", "backend")
if BACKEND not in sys.path:
    sys.path.insert(0, BACKEND)

from core import HttpError, parse_media
from providers import thesubtitledb


class FakeHttp:
    def __init__(self, json_map=None, body=b"", error=None, filename=""):
        self.json_map = json_map or {}
        self.body = body
        self.error = error
        self.filename = filename
        self.calls = []

    def get_json(self, url, headers=None, **kwargs):
        self.calls.append(("json", url, headers or {}))
        if self.error:
            raise self.error
        for key, value in self.json_map.items():
            if key in url:
                return value
        return None

    def get(self, url, headers=None, **kwargs):
        self.calls.append(("get", url, headers or {}))
        return type("Response", (), {
            "status": 200, "url": url, "headers": {}, "body": self.body,
            "filename": self.filename,
        })()


class TheSubtitleDBTests(unittest.TestCase):
    def test_movie_returns_turkish_human_subtitles_and_metadata(self):
        q = parse_media({"filename": "Inception.2010.1080p.BluRay.mkv"})
        q.imdb_id = "tt1375666"
        http = FakeHttp(json_map={"/v1/by-imdb/tt1375666": {
            "title": {"name": "Inception", "year": 2010},
            "subtitles": {"items": [
                {"id": 8318537, "language": "tr", "format": "srt", "cues": 1594,
                 "duration_s": 8449, "encoding": "utf-8-sig", "release_name": "Inception.2010.1080p.WEB-DL",
                 "hearing_impaired": False, "fps": 25, "uploader": "çevirmen", "ai": None,
                 "download_url": "https://api.thesubtitledb.org/get/8318537"},
                {"id": 2, "language": "en", "format": "srt", "release_name": "English"},
                {"id": 3, "language": "tr", "format": "srt", "ai": "translated", "release_name": "AI"},
                {"id": 4, "language": "tr", "format": "exe", "release_name": "bad"},
            ]},
        }})

        items = thesubtitledb.search(http, q, {})

        self.assertEqual([item["id"] for item in items], ["8318537"])
        self.assertEqual(items[0]["provider"], "thesubtitledb")
        self.assertEqual(items[0]["fps"], 25.0)
        self.assertIn("1594 satır", items[0]["note"])
        self.assertIn("/v1/by-imdb/tt1375666?lang=tr", http.calls[0][1])
        self.assertIn("ai=exclude", http.calls[0][1])

    def test_anime_episode_uses_exact_imdb_episode_endpoint(self):
        q = parse_media({"filename": "[SubsPlease] Sousou no Frieren - 03 (1080p).mkv"})
        q.imdb_id = "tt22248376"
        http = FakeHttp(json_map={"/season/1/episode/3": {
            "title": {"name": "Frieren: Beyond Journey's End", "year": 2023},
            "subtitles": {"items": [
                {"id": 13015253, "language": "tr", "format": "srt", "cues": 301,
                 "release_name": "[SubsPlease] Sousou no Frieren - 03 (1080p) [7EF3F175]",
                 "fps": 23.976, "uploader": "BatuMFs", "ai": None,
                 "download_url": "https://api.thesubtitledb.org/get/13015253"},
            ]},
        }})

        items = thesubtitledb.search(http, q, {})

        self.assertEqual(len(items), 1)
        self.assertEqual(items[0]["episode"], 3)
        self.assertEqual(items[0]["season"], 1)
        self.assertIn("/v1/by-imdb/tt22248376/season/1/episode/3?", http.calls[0][1])

    def test_title_fallback_when_no_imdb_match(self):
        q = parse_media({"filename": "Some Unknown Show S02E04.mkv"})
        http = FakeHttp(json_map={"/v1/by-title?": {
            "title": {"name": "Some Unknown Show", "year": 2024},
            "subtitles": {"items": [
                {"id": 52, "language": "tr", "format": "vtt", "release_name": "Some Unknown Show S02E04",
                 "ai": None, "download_url": "https://api.thesubtitledb.org/get/52"},
            ]},
        }})

        with patch("providers.thesubtitledb.resolve_imdb_id", return_value=""):
            items = thesubtitledb.search(http, q, {})

        self.assertEqual(items[0]["id"], "52")
        self.assertEqual(items[0]["episode"], 4)
        self.assertIn("type=tv", http.calls[0][1])
        self.assertIn("Some+Unknown+Show+S02E04", http.calls[0][1])

    def test_download_uses_tsdb_get_endpoint_and_fallback_filename(self):
        http = FakeHttp(body=b"1\n00:00:01,000 --> 00:00:02,000\nMerhaba\n")
        content, filename = thesubtitledb.download(http, {"id": "8318537", "filename": "TSDB-8318537.srt"}, {})
        self.assertIn(b"Merhaba", content)
        self.assertEqual(filename, "TSDB-8318537.srt")
        self.assertEqual(http.calls[0][1], "https://api.thesubtitledb.org/get/8318537")

    def test_not_found_is_empty_but_rate_limit_is_not_hidden(self):
        q = parse_media({"filename": "Inception.2010.mkv"})
        q.imdb_id = "tt1375666"
        self.assertEqual(thesubtitledb.search(FakeHttp(error=HttpError(404, "api.thesubtitledb.org")), q, {}), [])
        with self.assertRaises(HttpError):
            thesubtitledb.search(FakeHttp(error=HttpError(429, "api.thesubtitledb.org")), q, {})


if __name__ == "__main__":
    unittest.main()
