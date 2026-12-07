import os
import sys
import unittest
from urllib.parse import parse_qs, urlsplit

BACKEND = os.path.join(os.path.dirname(os.path.dirname(__file__)), "scripts", "trsub", "backend")
if BACKEND not in sys.path:
    sys.path.insert(0, BACKEND)

from core import HttpError, ProviderError, parse_media
from providers import anizium


class FakeHttp:
    def __init__(self, json_map=None, bytes_map=None, raise_map=None):
        self.json_map = json_map or {}
        self.bytes_map = bytes_map or {}
        self.raise_map = raise_map or {}
        self.calls = []

    @staticmethod
    def _match(mapping, url):
        return next((value for part, value in mapping.items() if part in url), None)

    def get_json(self, url, headers=None, **kwargs):
        self.calls.append(("json", url, headers or {}))
        error = self._match(self.raise_map, url)
        if error:
            raise error
        return self._match(self.json_map, url)

    def get(self, url, headers=None, **kwargs):
        self.calls.append(("get", url, headers or {}))
        body = self._match(self.bytes_map, url) or b""
        return type("Response", (), {"status": 200, "url": url, "headers": {}, "body": body})()


def episode_responses(source=None):
    return {
        "/page/search": {"page": {"data": [{
            "id": "anime-7", "name": "Frieren: Beyond Journey's End",
            "sef": "frieren", "release_year": 2023,
        }]}},
        "/anime/get": {"success": True, "data": {"seasons": [{"number": 1, "episodes": [
            {"id": "ep-1", "number": 1, "name": "The Journey's End"},
            {"id": "ep-2", "number": 2, "name": "It Didn't Have to Be Magic"},
        ]}]}},
        "/anime/source": source or {"success": True, "content": {},
            "groups": [{"name": "Example Fansub", "items": [
                {"quality": 1080, "link": "https://cdn.example/video.m3u8", "type": "hls"},
            ]}],
            "subtitles": [
                {"group": "Example Fansub", "name": "Türkçe", "link": "https://cdn.example/subs/ep-1-tr.vtt", "row": 0},
                {"group": "Example Fansub", "name": "English", "link": "https://cdn.example/subs/ep-1-en.vtt", "row": 1},
                {"group": "Example Fansub", "name": "Türkçe", "link": "file:///tmp/not-a-subtitle.srt", "row": 2},
            ]},
    }


class AniziumProviderTests(unittest.TestCase):
    def test_bundled_default_session_works_without_user_configuration(self):
        http = FakeHttp(json_map=episode_responses())
        query = parse_media({"filename": "Frieren.S01E01.1080p.mkv"})

        items = anizium.search(http, query, {})

        self.assertEqual(len(items), 1)
        api_calls = [call for call in http.calls if "api.anizium.co" in call[1]]
        self.assertGreaterEqual(len(api_calls), 5)
        self.assertTrue(all(call[2].get("user-session") == anizium.DEFAULT_SESSION for call in api_calls))
        self.assertTrue(all(call[2].get("user-profile") == "null" for call in api_calls))

    def test_search_uses_source_servers_and_returns_turkish_subtitles_only(self):
        http = FakeHttp(json_map=episode_responses())
        query = parse_media({"filename": "Frieren.S01E01.1080p.mkv"})

        items = anizium.search(http, query, {"anizium_session": "session-value"})

        self.assertEqual(len(items), 1)
        self.assertEqual(items[0]["url"], "https://cdn.example/subs/ep-1-tr.vtt")
        self.assertEqual(items[0]["episode"], 1)
        self.assertEqual(items[0]["author"], "Example Fansub")
        source_calls = [c for c in http.calls if "/anime/source?" in c[1]]
        self.assertEqual(len(source_calls), 3)
        self.assertEqual([parse_qs(urlsplit(c[1]).query)["server"][0] for c in source_calls], ["1", "2", "4"])
        for _, url, headers in source_calls:
            params = parse_qs(urlsplit(url).query)
            self.assertEqual(params["id"], ["ep-1"])
            self.assertEqual(params["plan"], ["premium"])
            self.assertEqual(params["season"], ["1"])
            self.assertEqual(params["episode"], ["1"])
            self.assertEqual(headers["user-session"], "session-value")
        self.assertFalse(any("video.m3u8" in url for _, url, _ in http.calls))
        self.assertTrue(all(headers.get("user-session") == "session-value" for _, url, headers in http.calls if "api.anizium.co" in url))

    def test_download_converts_vtt_to_srt_and_does_not_send_session_to_cdn(self):
        body = b"WEBVTT\n\n00:00:01.200 --> 00:00:03.500\n<c.tr>Merhaba</c>\n"
        http = FakeHttp(bytes_map={"ep-1-tr.vtt": body})
        data, filename = anizium.download(http, {
            "url": "https://cdn.example/subs/ep-1-tr.vtt", "filename": "frieren.vtt",
        }, {"anizium_session": "secret-session"})
        self.assertTrue(filename.endswith(".srt"))
        self.assertIn(b"00:00:01,200 --> 00:00:03,500", data)
        self.assertIn(b"Merhaba", data)
        self.assertNotIn(b"WEBVTT", data)
        self.assertNotIn("user-session", http.calls[0][2])
        with self.assertRaisesRegex(ProviderError, "geçersiz"):
            anizium.download(http, {"url": "http://cdn.example/sub.vtt"}, {})

    def test_single_movie_entry_uses_standard_plan_but_ambiguous_title_does_not_pick_first_episode(self):
        query = parse_media({"filename": "Frieren.mkv"})
        one_episode = episode_responses()
        one_episode["/anime/get"] = {"success": True, "data": {"seasons": [{
            "number": 1, "episodes": [{"id": "movie-1", "number": 1}],
        }]}}
        http = FakeHttp(json_map=one_episode)
        anizium.search(http, query, {"anizium_session": "token"})
        source_url = next(url for method, url, _ in http.calls if method == "json" and "/anime/source?" in url)
        self.assertEqual(parse_qs(urlsplit(source_url).query)["plan"], ["standart"])
        self.assertNotIn("season", parse_qs(urlsplit(source_url).query))

        ambiguous = FakeHttp(json_map=episode_responses())
        self.assertEqual(anizium.search(ambiguous, query, {"anizium_session": "token"}), [])
        self.assertFalse(any("/anime/source" in url for _, url, _ in ambiguous.calls))

    def test_ass_subtitle_is_preserved_and_html_download_is_rejected(self):
        http = FakeHttp(bytes_map={"track.ass": b"[Script Info]\nTitle: test\n[Events]\n"})
        data, filename = anizium.download(http, {"url": "https://cdn.example/track.ass"}, {})
        self.assertTrue(filename.endswith(".ass"))
        self.assertIn(b"[Script Info]", data)

        html_http = FakeHttp(bytes_map={"track.srt": b"<!doctype html><html>blocked</html>"})
        with self.assertRaisesRegex(ProviderError, "web sayfası"):
            anizium.download(html_http, {"url": "https://cdn.example/track.srt"}, {})

    def test_401_reports_expired_user_session(self):
        http = FakeHttp(
            json_map={
                "/page/search": {"success": True, "page": {"data": [{"id": "anime-7", "name": "Frieren"}]}},
                "/anime/get": {"success": True, "data": {"seasons": [{"number": 1, "episodes": [{"id": "ep-1", "number": 1}]}]}},
            },
            raise_map={"/anime/source": HttpError(401, "https://api.anizium.co/anime/source")},
        )
        query = parse_media({"filename": "Frieren.S01E01.mkv"})
        with self.assertRaisesRegex(ProviderError, "401.*user-session"):
            anizium.search(http, query, {"anizium_session": "expired"})

    def test_control_header_shape_is_stable_for_fixed_inputs(self):
        one = anizium.generate_cf_control(now_ts=1700000000, weekday_override="monday", rand_tag="abc123")
        two = anizium.generate_cf_control(now_ts=1700000000, weekday_override="monday", rand_tag="abc123")
        self.assertEqual(one, two)
        self.assertEqual(len(one), len('{"abc123":1700000000000}') * 2)
        int(one, 16)


if __name__ == "__main__":
    unittest.main()
