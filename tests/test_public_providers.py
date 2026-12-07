import io
import os
import sys
import unittest
import zipfile
from types import SimpleNamespace

BACKEND = os.path.join(os.path.dirname(os.path.dirname(__file__)), "scripts", "trsub", "backend")
if BACKEND not in sys.path:
    sys.path.insert(0, BACKEND)

from providers import animekalesi, subf2m, tvsubtitles


def make_zip(name="sample.srt"):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as archive:
        archive.writestr(name, "1\n00:00:01,000 --> 00:00:02,000\nMerhaba\n")
    return buf.getvalue()


class FakeHttp:
    def __init__(self, pages=None, binaries=None):
        self.pages = pages or {}
        self.binaries = binaries or {}
        self.urls = []

    def get_text(self, url, headers=None):
        self.urls.append(url)
        if url not in self.pages:
            raise AssertionError("unexpected URL: " + url)
        return self.pages[url]

    def get(self, url, headers=None, referer=None):
        self.urls.append(url)
        return SimpleNamespace(body=self.binaries[url], filename=url.rsplit("/", 1)[-1])


class PublicProviderTests(unittest.TestCase):
    def test_tvsubtitles_finds_turkish_episode_and_downloads_zip(self):
        q = SimpleNamespace(title="Scrubs", episode=5, season=1, year=2001)
        detail = "<h1>Download Scrubs 1x05 subtitles</h1><b>rip:</b><span>DVDRip</span>"
        http = FakeHttp(
            pages={
                "https://www.tvsubtitles.net/tvshows.html": '<tr><td><a href="/tvshow-26-1.html">Scrubs</a></td></tr>',
                "https://www.tvsubtitles.net/tvshow-26-1.html": '<tr><td>1x05</td><td><a href="/subtitle-1048.html"><img src="/images/flags/tr.gif"></a></td></tr>',
                "https://www.tvsubtitles.net/subtitle-1048.html": detail,
            },
            binaries={"https://www.tvsubtitles.net/download-1048.html": make_zip("Scrubs.S01E05.srt")},
        )
        results = tvsubtitles.search(http, q, {})
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0]["id"], "1048")
        payload, filename = tvsubtitles.download(http, results[0], {})
        self.assertTrue(zipfile.is_zipfile(io.BytesIO(payload)))
        self.assertEqual(filename, "tvsubtitles-1048.zip")

    def test_subf2m_resolves_detail_download_button(self):
        q = SimpleNamespace(title="The Rip", episode=None, season=None, year=2024)
        search_url = "https://subf2m.co/subtitles/searchbytitle?query=The%20Rip%202024&l="
        lang_url = "https://subf2m.co/subtitles/the-rip-season-1-2024/turkish"
        detail_url = "https://subf2m.co/subtitles/the-rip-season-1-2024/turkish/12345"
        pages = {
            search_url: '<div class="title"><a href="/subtitles/the-rip-season-1-2024">The Rip 2024</a></div>',
            lang_url: '<li class="item"><ul class="scrolllist"><li>The.Rip.2024.1080p.WEB-DL</li></ul><a class="download" href="/subtitles/the-rip-season-1-2024/turkish/12345">Download</a></li>',
            detail_url: '<a id="downloadButton" href="/download/the-rip-tr.zip">Download</a>',
        }
        archive = make_zip("The.Rip.2024.srt")
        http = FakeHttp(pages, {"https://subf2m.co/download/the-rip-tr.zip": archive})
        results = subf2m.search(http, q, {})
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0]["url"], "https://subf2m.co/download/the-rip-tr.zip")
        body, _filename = subf2m.download(http, results[0], {})
        self.assertTrue(zipfile.is_zipfile(io.BytesIO(body)))

    def test_animekalesi_finds_turkish_subtitle_route_for_episode(self):
        q = SimpleNamespace(title="Shingeki no Kyojin", episode=1, season=1, year=2013, is_anime=True)
        pages = {
            "https://animekalesi.com/tum-anime-serileri.html": '<a href="/bolumler-186-shingeki-no-kyojin.html">Shingeki no Kyojin</a>',
            "https://animekalesi.com/altyazib-186-shingeki-no-kyojin.html": '<a href="/indir_bolum-3972-shingeki-no-kyojin-1-bolum.html" title="Shingeki no Kyojin 1. Bölüm Türkçe altyazısı">İndir</a>',
            "https://animekalesi.com/indir_bolum-3972-shingeki-no-kyojin-1-bolum.html": '<a href="/sa-3972-indir">Türkçe Altyazıyı İndir</a>',
        }
        http = FakeHttp(pages, {"https://animekalesi.com/sa-3972-indir": b"1\n00:00:01,000 --> 00:00:02,000\nMerhaba\n"})
        results = animekalesi.search(http, q, {})
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0]["id"], "3972")
        body, filename = animekalesi.download(http, results[0], {})
        self.assertIn(b"Merhaba", body)
        self.assertTrue(filename.endswith(".srt"))


if __name__ == "__main__":
    unittest.main()
