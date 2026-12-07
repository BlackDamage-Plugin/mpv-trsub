import os
import sys
import unittest
from types import SimpleNamespace
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'scripts', 'trsub', 'backend'))
from core import parse_media, ProviderError
from providers import animekalesi_archive as a, anizium

class Http:
    def __init__(self, paths, body=b'1\n00:00:01,000 --> 00:00:02,000\nMerhaba\n'):
        self.paths, self.body, self.urls = paths, body, []
    def get_json(self, url):
        self.urls.append(url)
        return {'tree': [{'type': 'blob', 'path': p} for p in self.paths]}
    def get(self, url, headers=None):
        self.urls.append(url)
        return SimpleNamespace(body=self.body)

class ArchiveTests(unittest.TestCase):
    def test_search_download_exact(self):
        http = Http(['altyazilar/Another/Another-01.srt', 'altyazilar/Another/Another-02.srt', 'altyazilar/Another 2/Another 2-01.ass'])
        items = a.search(http, parse_media({'filename': 'Another - 01.mkv'}), {})
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0]['filename'], 'Another-01.srt')
        body, name = a.download(http, items[0], {})
        self.assertIn(b'Merhaba', body)
        self.assertEqual(name, 'Another-01.srt')
    def test_season_and_non_anime(self):
        http = Http(['altyazilar/Shingeki no Kyojin/Shingeki no Kyojin-01.srt', 'altyazilar/Shingeki no Kyojin 2/Shingeki no Kyojin 2-01.ass'])
        q = parse_media({'filename':'Shingeki no Kyojin S02E01.mkv'})
        self.assertEqual(a.search(http, q, {})[0]['filename'], 'Shingeki no Kyojin 2-01.ass')
    def test_ambiguity_and_no_episode(self):
        http = Http(['altyazilar/Hunter x Hunter (1999)/Hunter x Hunter (1999)-01.srt', 'altyazilar/Hunter x Hunter (2011)/Hunter x Hunter (2011)-01.srt'])
        self.assertEqual(a.search(http, parse_media({'filename':'Hunter x Hunter - 01.mkv'}), {}), [])
        self.assertEqual(a.search(http, parse_media({'filename':'Another.mkv'}), {}), [])
    def test_invalid_body_and_untrusted_path(self):
        for body in (b'version https://git-lfs.github.com/spec/v1\n', b'<html>oops', b'{"error":"oops"}', b'noise'):
            with self.assertRaises(ProviderError): a.download(Http([],body), {'id':'altyazilar/Another/Another-01.srt'}, {})
        with self.assertRaises(ProviderError): a.download(Http([]), {'id':'altyazilar/../evil.srt'}, {})
    def test_tr_language(self):
        for value in ('zh', 'id', '', 'English'): self.assertFalse(anizium._is_tr_lang(value))
        for value in ('tr', 'tur', 'Türkçe', 'Turkish'): self.assertTrue(anizium._is_tr_lang(value))

if __name__ == '__main__': unittest.main()
