#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Mocked contract tests for the SubSource API provider (no network access)."""
import os
import sys
import unittest
import zipfile
from io import BytesIO
from urllib.parse import urlparse, parse_qs

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BACKEND = os.path.join(ROOT, "scripts", "trsub", "backend")
if BACKEND not in sys.path:
    sys.path.insert(0, BACKEND)

from core import HttpError, Query, SkipProvider, ProviderError  # noqa: E402
from providers import subsource  # noqa: E402


class FakeHttp:
    def __init__(self):
        self.json_calls = []
        self.get_calls = []
        archive = BytesIO()
        with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED) as bundle:
            bundle.writestr("Example.Series.S02E07.tr.srt", "1\n00:00:01,000 --> 00:00:02,000\nMerhaba\n")
        self.archive = archive.getvalue()

    def get_json(self, url, **kwargs):
        self.json_calls.append((url, kwargs))
        parsed = urlparse(url)
        params = parse_qs(parsed.query)
        if parsed.path.endswith("/movies/search"):
            return {"success": True, "data": [{
                "movieId": 321,
                "title": "Example Series",
                "releaseYear": 2025,
                "type": "series",
                "season": 2,
            }]}
        if parsed.path.endswith("/subtitles"):
            return {"success": True, "data": [
                {"subtitleId": 101, "language": "Turkish", "releaseInfo": ["Example.Series.S02E07.1080p.WEB-DL"], "downloads": 12},
                {"subtitleId": 102, "language": "turkish", "releaseInfo": ["Example.Series.S02E08.1080p.WEB-DL"]},
                {"subtitleId": 103, "language": "English", "releaseInfo": ["Example.Series.S02E07.English"]},
            ]}
        raise AssertionError("Unexpected API path: %s %s" % (parsed.path, params))

    def get(self, url, **kwargs):
        self.get_calls.append((url, kwargs))
        return type("Response", (), {"status": 200, "body": self.archive, "filename": "subtitle.zip"})()


class SubSourceTests(unittest.TestCase):
    def test_missing_key_is_skipped_with_setup_hint(self):
        with self.assertRaises(SkipProvider) as caught:
            subsource.search(FakeHttp(), Query(title="Example"), {})
        self.assertIn("API anahtarı", str(caught.exception))

    def test_search_auth_filters_language_and_wrong_episode(self):
        http = FakeHttp()
        q = Query(title="Example Series", year=2025, season=2, episode=7, is_series=True)
        results = subsource.search(http, q, {"subsource_api_key": "personal-test-key"})

        self.assertEqual([row["id"] for row in results], ["101"])
        self.assertEqual(results[0]["episode"], 7)
        self.assertEqual(results[0]["provider"], "subsource")
        self.assertEqual(len(http.json_calls), 2)
        search_url, search_options = http.json_calls[0]
        self.assertEqual(parse_qs(urlparse(search_url).query)["searchType"], ["text"])
        self.assertEqual(parse_qs(urlparse(search_url).query)["type"], ["series"])
        self.assertEqual(search_options["headers"]["X-API-Key"], "personal-test-key")
        subtitle_url, subtitle_options = http.json_calls[1]
        self.assertEqual(parse_qs(urlparse(subtitle_url).query)["language"], ["turkish"])
        self.assertEqual(subtitle_options["headers"]["X-API-Key"], "personal-test-key")

    def test_download_uses_key_and_returns_archive(self):
        http = FakeHttp()
        body, filename = subsource.download(http, {"id": "101"}, {"subsource_api_key": "personal-test-key"})
        self.assertTrue(body.startswith(b"PK"))
        self.assertEqual(filename, "subtitle.zip")
        with zipfile.ZipFile(BytesIO(body)) as archive:
            self.assertEqual(archive.namelist(), ["Example.Series.S02E07.tr.srt"])
            self.assertIn("Merhaba", archive.read(archive.namelist()[0]).decode("utf-8"))
        self.assertEqual(http.get_calls[0][1]["headers"]["X-API-Key"], "personal-test-key")

    def test_bad_auth_is_explained_instead_of_looking_like_no_results(self):
        class Unauthorized(FakeHttp):
            def get_json(self, url, **kwargs):
                raise HttpError(403, url, b"invalid key")

        with self.assertRaises(ProviderError) as caught:
            subsource.search(Unauthorized(), Query(title="Example"), {"subsource_api_key": "bad"})
        self.assertIn("anahtarı reddedildi", str(caught.exception))


if __name__ == "__main__":
    unittest.main()
