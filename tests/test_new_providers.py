import os
import sys
import unittest

BACKEND = os.path.join(os.path.dirname(os.path.dirname(__file__)), "scripts", "trsub", "backend")
if BACKEND not in sys.path:
    sys.path.insert(0, BACKEND)

from core import HttpError, parse_media
from providers import anizium, gestdown, yifysubtitles


class FakeHttp:
    def __init__(self, json_map=None, text_map=None, bytes_map=None, raise_map=None):
        self.json_map = json_map or {}
        self.text_map = text_map or {}
        self.bytes_map = bytes_map or {}
        self.raise_map = raise_map or {}
        self.calls = []

    def _match(self, mapping, url):
        for k, v in mapping.items():
            if k in url:
                return v
        return None

    def get_json(self, url, headers=None, **kw):
        self.calls.append(("json", url, headers or {}))
        err = self._match(self.raise_map, url)
        if err:
            raise err
        return self._match(self.json_map, url)

    def get_text(self, url, headers=None, **kw):
        self.calls.append(("text", url, headers or {}))
        return self._match(self.text_map, url) or ""

    def get(self, url, headers=None, **kw):
        self.calls.append(("get", url, headers or {}))
        body = self._match(self.bytes_map, url) or b""
        return type("Resp", (), {"status": 200, "url": url, "headers": {}, "body": body, "text": body.decode("utf-8", "replace")})()


class AniziumProviderTests(unittest.TestCase):
    def test_bundled_default_session_is_used_without_user_input(self):
        q = parse_media({"filename": "Frieren.S01E05.1080p.mkv"})
        http = FakeHttp(json_map={
            "/page/search": {"success": True, "page": {"data": [{"ID": "a1", "name": "Frieren"}]}},
            "/anime/get": {"success": True, "data": {"episodes": [{"ID": "e5", "number": 5}]}},
            "/anime/source": {"success": True, "subtitles": []},
        })
        anizium.search(http, q, {})
        self.assertTrue(http.calls)
        self.assertTrue(all(headers.get("user-session") == anizium.DEFAULT_SESSION for _, _, headers in http.calls))

    def test_cf_control_deterministic_xor(self):
        tok = anizium.generate_cf_control(now_ts=1700000000, weekday_override="monday", rand_tag="abc123")
        self.assertEqual(len(tok), len('{"abc123":1700000000000}') * 2)
        int(tok, 16)

    def test_search_and_vtt_to_srt_subtitle_only(self):
        q = parse_media({"filename": "Frieren.S01E01.1080p.mkv"})
        vtt = b"WEBVTT\n\n00:00:01.200 --> 00:00:03.500\n<c.tr>Merhaba dunya</c>\n"
        http = FakeHttp(
            json_map={
                "/page/search": {"success": True, "page": {"data": [{"ID": "8265", "name": "Frieren: Beyond Journey's End", "sef": "frieren", "release_year": 2023}]}},
                "/anime/get": {"success": True, "data": {"episodes": [{"ID": "ep1", "number": 1, "name": "Yolculugun Sonu"}]}},
                "/anime/source": {
                    "success": True,
                    "data": [{
                        "name": "Anizium Fansub",
                        "video": "https://cdn.example/video.m3u8",
                        "subtitles": [
                            {"lang": "tr", "label": "Türkçe", "url": "https://cdn.example/subs/ep1-tr.vtt"},
                            {"lang": "en", "label": "English", "url": "https://cdn.example/subs/ep1-en.vtt"},
                        ],
                    }],
                },
            },
            bytes_map={"ep1-tr.vtt": vtt},
        )
        items = anizium.search(http, q, {"anizium_session": "my-sess-token"})
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0]["url"], "https://cdn.example/subs/ep1-tr.vtt")
        # Video URL must never be fetched
        self.assertFalse(any("video.m3u8" in u for _, u, _ in http.calls))
        # user-session header sent on /anime/source
        src_call = next(c for c in http.calls if "/anime/source" in c[1])
        self.assertEqual(src_call[2].get("user-session"), "my-sess-token")

        data, fname = anizium.download(http, items[0], {"anizium_session": "my-sess-token"})
        self.assertTrue(fname.endswith(".srt"))
        text = data.decode("utf-8")
        self.assertIn("00:00:01,200 --> 00:00:03,500", text)
        self.assertIn("Merhaba dunya", text)
        self.assertNotIn("WEBVTT", text)

    def test_invalid_session_reports_401(self):
        q = parse_media({"filename": "Frieren.S01E01.1080p.mkv"})
        http = FakeHttp(
            json_map={
                "/page/search": {"success": True, "page": {"data": [{"ID": "8265", "name": "Frieren"}]}},
                "/anime/get": {"success": True, "data": {"episodes": [{"ID": "ep1", "number": 1}]}},
            },
            raise_map={"/anime/source": HttpError(401, "api.anizium.co", b"401")},
        )
        with self.assertRaises(Exception) as ctx:
            anizium.search(http, q, {"anizium_session": "expired"})
        self.assertIn("401", str(ctx.exception))


class YifyAndGestdownTests(unittest.TestCase):
    def test_yifysubtitles_parses_turkish_rows(self):
        q = parse_media({"filename": "The.Dark.Knight.2008.1080p.BluRay.mkv"})
        q.imdb_id = "tt0468569"
        html = '''
        <tr data-id="99050">
          <td class="rating-cell"><span class="label label-success">4</span></td>
          <td class="flag-cell"><span class="sub-lang">Turkish</span></td>
          <td><a href="/subtitles/the-dark-knight-2008-turkish-yify-99050"><span class="text-muted">subtitle</span> The Dark Knight</a></td>
          <td class="uploader-cell"><a href="/user/tester">tester</a></td>
        </tr>
        <tr data-id="99051">
          <td class="rating-cell"><span>2</span></td>
          <td class="flag-cell"><span class="sub-lang">English</span></td>
          <td><a href="/subtitles/en-99051">The Dark Knight</a></td>
        </tr>'''
        http = FakeHttp(text_map={"movie-imdb/tt0468569": html})
        items = yifysubtitles.search(http, q, {})
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0]["url"], "https://yifysubtitles.ch/subtitle/the-dark-knight-2008-turkish-yify-99050.zip")
        self.assertEqual(items[0]["author"], "tester")

    def test_gestdown_parses_turkish_episode(self):
        q = parse_media({"filename": "The.Last.of.Us.S01E01.1080p.WEB.mkv"})
        http = FakeHttp(
            json_map={
                "/shows/search/": {"shows": [{"id": "sh1", "name": "The Last of Us"}]},
                "/subtitles/get/sh1/1/1/Turkish": {
                    "episode": {"show": "The Last of Us", "season": 1, "number": 1},
                    "matchingSubtitles": [{
                        "subtitleId": "sub1",
                        "version": "HMAX.WEBRip.x264-SMURF",
                        "completed": True,
                        "hearingImpaired": False,
                        "corrected": True,
                        "downloadUri": "/subtitles/download/sub1",
                        "downloadCount": 69,
                        "source": "Addic7ed",
                    }],
                },
            }
        )
        items = gestdown.search(http, q, {})
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0]["url"], "https://api.gestdown.info/subtitles/download/sub1")
        self.assertEqual(items[0]["downloads"], 69)


if __name__ == "__main__":
    unittest.main()
