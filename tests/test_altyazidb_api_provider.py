#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""AltyaziDB resmî REST API (altyazidb_api) için ağsız sözleşme testleri.

Doğrulanan davranış:
  * anahtar yoksa sağlayıcı sessizce atlanır (SkipProvider)
  * IMDb varsa nokta atışı arama, yoksa başlık araması
  * sadece Türkçe satırlar döner, yanlış bölüm elenir, PAKET korunur
  * ai_ceviri / hearing_impaired / forced bayrakları doğru eşlenir
  * indirme X-API-Key gönderir ve arşivi aynen döndürür
"""
import os
import sys
import unittest
import zipfile
from io import BytesIO
from urllib.parse import parse_qs, urlparse

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BACKEND = os.path.join(ROOT, "scripts", "trsub", "backend")
if BACKEND not in sys.path:
    sys.path.insert(0, BACKEND)

from core import HttpError, ProviderError, Query, SkipProvider  # noqa: E402
from providers import altyazidb_api  # noqa: E402

KEY = {"altyazidb_api_key": "test-key-123"}


def _zip_bytes():
    buf = BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("Dune.Part.Two.2024.tr.srt",
                   "1\n00:00:01,000 --> 00:00:02,000\nMerhaba\n")
    return buf.getvalue()


class FakeHttp:
    def __init__(self, rows=None, movie=None):
        self.json_calls = []
        self.get_calls = []
        self.archive = _zip_bytes()
        self.rows = rows if rows is not None else [
            {
                "id": 551,
                "language": "tr",
                "season": None,
                "episode": None,
                "fps": 23.976,
                "duration": "02:46:02",
                "releases": ["Dune.Part.Two.2024.1080p.WEB-DL"],
                "versions": [{"file": "Dune.Part.Two.2024.2160p.BluRay"}],
                "downloads": 4200,
                "translator": "cevirmen",
                "uploader": "yukleyen",
                "forced": 0,
                "hearing_impaired": 0,
                "ai_ceviri": 0,
                "archive_url": "https://altyazidb.com/api/v1/subtitle?sub_id=551",
            },
            {
                "id": 552,
                "language": "en",
                "releases": ["Dune.Part.Two.2024.1080p.WEB-DL"],
                "downloads": 10,
            },
            {
                "id": 553,
                "language": "tr",
                "season": 2,
                "episode": "5",
                "releases": ["Show.S02E05.1080p"],
                "hearing_impaired": 1,
                "ai_ceviri": 1,
                "downloads": 30,
            },
            {
                "id": 554,
                "language": "tr",
                "season": 2,
                "episode": "PAKET",
                "is_package": 1,
                "episode_range": "1-10",
                "releases": ["Show.S02.PACK"],
                "translator_note": "sezon paketi",
            },
            {
                "id": 555,
                "language": "tr",
                "season": 2,
                "episode": "7",
                "forced": 1,
                "foreign_parts": 1,
                "releases": ["Show.S02E07.1080p"],
            },
        ]
        self.movie = movie or {"title": "Dune: Part Two", "year": 2024}

    def get_json(self, url, **kwargs):
        parsed = urlparse(url)
        if parsed.netloc != "altyazidb.com":
            # IMDb çözümleme (cinemeta / imdb suggest) — testte sonuç yok
            return {}
        self.json_calls.append((url, kwargs))
        if parsed.path.endswith("/search"):
            return {"success": True, "data": self.rows, "movie": self.movie}
        raise AssertionError("unexpected API path: %s" % parsed.path)

    def get(self, url, **kwargs):
        self.get_calls.append((url, kwargs))
        return type("Response", (), {
            "status": 200, "body": self.archive, "filename": "altyazidb_551.zip",
        })()


class AltyaziDbApiTests(unittest.TestCase):
    def test_missing_key_is_skipped_with_setup_hint(self):
        with self.assertRaises(SkipProvider) as caught:
            altyazidb_api.search(FakeHttp(), Query(title="Dune", year=2024), {})
        self.assertIn("anahtarı yok", str(caught.exception))

    def test_imdb_search_sends_key_and_filters_turkish_only(self):
        http = FakeHttp()
        q = Query(title="Dune Part Two", year=2024, imdb_id="tt15239678")
        results = altyazidb_api.search(http, q, KEY)

        self.assertEqual([r["id"] for r in results], ["551"])
        row = results[0]
        self.assertEqual(row["provider"], "altyazidb_api")
        self.assertEqual(row["fps"], 23.976)
        self.assertEqual(row["duration"], "02:46:02")
        self.assertEqual(row["downloads"], 4200)
        self.assertEqual(row["releases"], ["Dune.Part.Two.2024.1080p.WEB-DL"])
        self.assertEqual(row["year"], 2024)
        self.assertEqual(row["title"], "Dune: Part Two")

        url, opts = http.json_calls[0]
        params = parse_qs(urlparse(url).query)
        self.assertEqual(params["imdb_id"], ["tt15239678"])
        self.assertEqual(params["lang"], ["tr"])
        self.assertEqual(params["content_type"], ["movie"])
        self.assertEqual(opts["headers"]["X-API-Key"], "test-key-123")

    def test_series_search_keeps_pack_and_drops_other_episodes(self):
        http = FakeHttp()
        q = Query(title="Show", season=2, episode=7, is_series=True)
        results = altyazidb_api.search(http, q, KEY)
        self.assertEqual([r["id"] for r in results], ["554", "555"])

        pack = next(r for r in results if r["id"] == "554")
        self.assertTrue(pack["pack"])
        self.assertIsNone(pack["episode"])
        self.assertEqual(pack["note"], "sezon paketi")

        forced = next(r for r in results if r["id"] == "555")
        self.assertTrue(forced["forced"])
        self.assertTrue(forced["foreign"])

        params = parse_qs(urlparse(http.json_calls[0][0]).query)
        self.assertEqual(params["season"], ["2"])
        self.assertEqual(params["episode"], ["7"])
        self.assertEqual(params["content_type"], ["series"])

    def test_title_fallback_when_request_has_no_imdb(self):
        http = FakeHttp()
        q = Query(title="Dune Part Two", year=2024)
        altyazidb_api.search(http, q, KEY)
        # IMDb yok → IMDb çözümleme ağı başarısız olur, doğrudan başlık araması yapılır
        first = parse_qs(urlparse(http.json_calls[0][0]).query)
        self.assertEqual(first.get("title", [""])[0], "Dune Part Two")

    def test_download_sends_key_and_returns_bytes(self):
        http = FakeHttp()
        body, name = altyazidb_api.download(
            http, {"id": "551", "url": "https://altyazidb.com/api/v1/subtitle?sub_id=551"}, KEY)
        self.assertTrue(body.startswith(b"PK"))
        self.assertEqual(name, "altyazidb_551.zip")
        self.assertEqual(http.get_calls[0][1]["headers"]["X-API-Key"], "test-key-123")

    def test_rejected_key_is_explained(self):
        class Unauthorized(FakeHttp):
            def get_json(self, url, **kwargs):
                raise HttpError(401, url, b"invalid key")

        with self.assertRaises(ProviderError) as caught:
            altyazidb_api.search(Unauthorized(), Query(title="Dune", imdb_id="tt15239678"), KEY)
        self.assertIn("anahtar reddedildi", str(caught.exception))

    def test_rate_limit_is_not_hidden(self):
        class Limited(FakeHttp):
            def get_json(self, url, **kwargs):
                raise HttpError(429, url, b"too many")

        with self.assertRaises(ProviderError) as caught:
            altyazidb_api.search(Limited(), Query(title="Dune", imdb_id="tt15239678"), KEY)
        self.assertIn("istek sınırı", str(caught.exception))


if __name__ == "__main__":
    unittest.main()
