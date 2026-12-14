import io
import json
import os
import sys
import tempfile
import unittest
import zipfile

BACKEND = os.path.join(os.path.dirname(os.path.dirname(__file__)), "scripts", "trsub", "backend")
if BACKEND not in sys.path:
    sys.path.insert(0, BACKEND)

import core
import trsub
from providers import anisub


class FakeResponse:
    def __init__(self, body, status=200, url="https://anisub.co/download", headers=None):
        self.body = body if isinstance(body, bytes) else body.encode("utf-8")
        self.status = status
        self.url = url
        self.headers = headers or {}

    @property
    def text(self):
        return self.body.decode("utf-8", "replace")

    @property
    def filename(self):
        cd = self.headers.get("Content-Disposition", "")
        import re
        import urllib.parse
        m = re.search(r"filename\*?=(?:UTF-8'')?\"?([^\";]+)", cd, re.I)
        if m:
            return urllib.parse.unquote(m.group(1).strip())
        return os.path.basename(urllib.parse.urlparse(self.url).path) or "download"


class FakeHttp:
    def __init__(self, json_map=None, text_map=None, raw_map=None):
        self.json_map = json_map or {}
        self.text_map = text_map or {}
        self.raw_map = raw_map or {}
        self.calls = []

    def get_json(self, url, **kw):
        self.calls.append(("json", url))
        for key, val in self.json_map.items():
            if key in url:
                return val
        raise AssertionError("Unexpected get_json URL: " + url)

    def get_text(self, url, **kw):
        self.calls.append(("text", url))
        for key, val in self.text_map.items():
            if key in url:
                return val
        raise AssertionError("Unexpected get_text URL: " + url)

    def get(self, url, **kw):
        self.calls.append(("get", url))
        for key, val in self.raw_map.items():
            if key in url:
                return val
        raise AssertionError("Unexpected get URL: " + url)


class AniSubProviderTests(unittest.TestCase):
    def test_search_filters_turkish_enriches_episodes_and_keeps_packs(self):
        api_payload = {
            "success": True,
            "data": {
                "data": [
                    {
                        "subtitle_id": 2689,
                        "subtitle_release_name": "YukiSubs",
                        "subtitle_language": "Türkçe",
                        "subtitle_translator": "Roxe",
                        "subtitle_type": "Web",
                        "content_type": "Bölüm",
                        "fps": "23.976",
                        "format": "ass",
                        "file_count": 1,
                        "description": "WEB sürümü",
                        "episode_description": None,
                        "visibility": "public",
                        "is_ai_translated": False,
                        "downloads_count": 92,
                        "url": "https://anisub.co/altyazi/2689",
                        "download_endpoint": "https://anisub.co/api/subtitles/2689/download",
                        "media_info": {
                            "title_romaji": "Sousou no Frieren 2nd Season",
                            "title_english": "Frieren: Beyond Journey's End Season 2",
                            "url_slug": "sousou-no-frieren-2nd-season",
                            "format": "TV",
                            "season_year": 2026,
                        },
                    },
                    {
                        "subtitle_id": 2664,
                        "subtitle_release_name": "YukiSubs",
                        "subtitle_language": "Türkçe",
                        "subtitle_translator": "Roxe",
                        "subtitle_type": "Web",
                        "content_type": "Bölüm",
                        "fps": "23.976",
                        "format": "ass",
                        "file_count": 1,
                        "episode_description": None,
                        "visibility": "public",
                        "is_ai_translated": False,
                        "downloads_count": 50,
                        "url": "https://anisub.co/altyazi/2664",
                        "download_endpoint": "https://anisub.co/api/subtitles/2664/download",
                        "media_info": {
                            "title_romaji": "Sousou no Frieren 2nd Season",
                            "title_english": "Frieren: Beyond Journey's End Season 2",
                            "url_slug": "sousou-no-frieren-2nd-season",
                            "format": "TV",
                            "season_year": 2026,
                        },
                    },
                    {
                        "subtitle_id": 2570,
                        "subtitle_release_name": "YukiSubs",
                        "subtitle_language": "Türkçe",
                        "subtitle_translator": "Roxe",
                        "subtitle_type": "Web",
                        "content_type": "Paket",
                        "fps": "23.976",
                        "format": "ass",
                        "file_count": 5,
                        "description": "1 - 5 V2 paket.",
                        "episode_description": None,
                        "visibility": "public",
                        "is_ai_translated": True,
                        "downloads_count": 120,
                        "url": "https://anisub.co/altyazi/2570",
                        "download_endpoint": "https://anisub.co/api/subtitles/2570/download",
                        "media_info": {
                            "title_romaji": "Sousou no Frieren 2nd Season",
                            "title_english": "Frieren: Beyond Journey's End Season 2",
                            "url_slug": "sousou-no-frieren-2nd-season",
                            "format": "TV",
                            "season_year": 2026,
                        },
                    },
                    {
                        "subtitle_id": 9999,
                        "subtitle_release_name": "EnglishSubs",
                        "subtitle_language": "İngilizce",
                        "content_type": "Bölüm: 10",
                        "format": "srt",
                        "file_count": 1,
                        "visibility": "public",
                        "media_info": {
                            "title_romaji": "Sousou no Frieren 2nd Season",
                            "url_slug": "sousou-no-frieren-2nd-season",
                            "format": "TV",
                            "season_year": 2026,
                        },
                    },
                ],
                "meta": {"current_page": 1, "last_page": 1, "total": 4},
            },
        }
        inertia_html = (
            '<html><body><script data-page="app" type="application/json">'
            + json.dumps({
                "props": {
                    "subtitles": [
                        {"subtitle_id": 2689, "episode_number": 10},
                        {"subtitle_id": 2664, "episode_number": 9},
                        {"subtitle_id": 2570, "episode_number": 0},
                    ]
                }
            })
            + "</script></body></html>"
        )
        http = FakeHttp(
            json_map={"/api/subtitles?": api_payload},
            text_map={"/anime/sousou-no-frieren-2nd-season": inertia_html},
        )
        q = core.parse_media({"filename": "Sousou.no.Frieren.S02E10.1080p.WEB-DL.mkv"})
        items = anisub.search(http, q, {})

        ids = [it["id"] for it in items]
        self.assertIn("2689", ids)
        self.assertIn("2570", ids)
        self.assertNotIn("2664", ids)  # Wrong episode (9 != 10)
        self.assertNotIn("9999", ids)  # English filtered out

        single = next(it for it in items if it["id"] == "2689")
        self.assertFalse(single["pack"])
        self.assertEqual(single["season"], 2)
        self.assertEqual(single["episode"], 10)
        self.assertFalse(single["machine"])

        pack = next(it for it in items if it["id"] == "2570")
        self.assertTrue(pack["pack"])
        self.assertEqual(pack["season"], 2)
        self.assertIsNone(pack["episode"])
        self.assertTrue(pack["machine"])

    def test_download_supports_json_cdn_redirect_and_pack_extraction(self):
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w") as zf:
            zf.writestr("fonts/test.ttf", b"FONTDATA")
            zf.writestr("1.srt", "1\n00:00:01,000 --> 00:00:02,000\nBolum 1\n")
            zf.writestr("5.srt", "1\n00:00:01,000 --> 00:00:02,000\nBolum 5 dogru altyazi\n")
            zf.writestr("12.srt", "1\n00:00:01,000 --> 00:00:02,000\nBolum 12\n")
        zip_bytes = buf.getvalue()

        http = FakeHttp(raw_map={
            "/api/subtitles/3622/download": FakeResponse(
                json.dumps({
                    "success": True,
                    "data": {
                        "download_url": "https://cdn.anisub.co/subtitles/3622-pack.zip",
                        "filename": "Akagi-Pack.zip",
                    },
                }),
                headers={"Content-Type": "application/json"},
            ),
            "cdn.anisub.co/subtitles/3622-pack.zip": FakeResponse(
                zip_bytes,
                url="https://cdn.anisub.co/subtitles/3622-pack.zip",
                headers={"Content-Type": "application/zip"},
            ),
        })
        item = {
            "provider": "anisub",
            "id": "3622",
            "url": "https://anisub.co/api/subtitles/3622/download",
            "page": "https://anisub.co/altyazi/3622",
            "pack": True,
            "_format": "srt",
        }
        data, fname = anisub.download(http, item, {})
        self.assertEqual(fname, "Akagi-Pack.zip")
        files = core.extract_archive(data, fname)
        q = core.parse_media({"filename": "Touhai.Densetsu.Akagi.S01E05.DVD.mkv"})
        subs = core.pick_subtitle_files(files, q)
        self.assertEqual(subs[0][0], "5.srt")
        self.assertIn(b"Bolum 5 dogru altyazi", subs[0][1])

    def test_download_supports_direct_binary_response(self):
        srt_bytes = b"1\n00:00:01,000 --> 00:00:03,000\nMerhaba dunya\n"
        http = FakeHttp(raw_map={
            "/api/subtitles/2689/download": FakeResponse(
                srt_bytes,
                headers={
                    "Content-Type": "application/octet-stream",
                    "Content-Disposition": 'attachment; filename="Frieren-10.srt"',
                },
            ),
        })
        item = {
            "provider": "anisub",
            "id": "2689",
            "url": "https://anisub.co/api/subtitles/2689/download",
            "page": "https://anisub.co/altyazi/2689",
            "_format": "srt",
        }
        data, fname = anisub.download(http, item, {})
        self.assertEqual(data, srt_bytes)
        self.assertEqual(fname, "Frieren-10.srt")

    def test_bare_single_digit_episode_matching_for_packs(self):
        self.assertEqual(core.episode_in_name("1.srt", allow_bare=True), (None, 1))
        self.assertEqual(core.episode_in_name("5.ass", allow_bare=True), (None, 5))
        self.assertEqual(core.episode_in_name("05.srt", allow_bare=True), (None, 5))
        self.assertEqual(core.episode_in_name("1.srt", allow_bare=False), (None, None))


if __name__ == "__main__":
    unittest.main()
