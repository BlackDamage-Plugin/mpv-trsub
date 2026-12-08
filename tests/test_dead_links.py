#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Kullaniciya gosterilen TUM dis baglantilar gercekten var mi?

Kullanici ekran goruntusunde `altyazidb.com/profil` -> "404 Not Found" gordu.
Sebep: AltyaziDB 2026'da DLE tabanli yeni siteye gecti; /profil diye bir yol
kalmadi (profil artik /user/<ad>/ altinda ve giris istiyor). Anahtar, giris
yapilmis oturumda Profil -> "Gelistirici API" sekmesinden alinir.

Bu test internet GEREKTIRMEZ; kaynaktaki URL'leri cikarip yasakli (oldugu
dogrulanmis) kaliplara karsi denetler ve her URL'in tek bir yerden yonetildigini
dogrular. Boylece ayni hata sinifi bir daha sessizce geri gelemez.

Ag testini elle calistirmak icin:  TRSUB_ONLINE=1 python -m unittest tests.test_dead_links
"""
import os
import re
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MAIN_LUA = os.path.join(ROOT, "scripts", "trsub", "main.lua")

# 2026-12-08'de canli dogrulandi: bu yollar 404/500 donduruyor.
DEAD_URLS = {
    "https://altyazidb.com/profil": "AltyaziDB DLE'ye gecti; /profil 404 (profil /user/<ad>/, giris ister)",
    "https://altyazidb.com/profil/": "ayni sekilde 404",
    "https://x.anizium.co": "eski Anizium web host'u HTTP 500; site anizium.de",
}

# Canli dogrulanmis, calisan adresler.
LIVE_URLS = {
    "https://altyazidb.com/index.php?do=login": "giris sayfasi (Profil -> Gelistirici API)",
    "https://anizium.de": "Anizium'un guncel web adresi",
    "https://api.anizium.de": "Anizium API koku (cevap veriyor)",
    "https://subdl.com/panel/api": "SubDL anahtar paneli (giris sayfasina yonlendiriyor)",
    "https://subsource.net/api-docs": "SubSource API dokumani",
    "https://altyazidb.com/api-docs.php": "AltyaziDB API v1.7.0 dokumani",
}


def read(path):
    with open(path, encoding="utf-8") as f:
        return f.read()


def lua_urls():
    """main.lua icindeki tum http(s) URL'lerini topla."""
    return set(re.findall(r'https?://[^\s"\'\)\]]+', read(MAIN_LUA)))


class NoDeadLinksTest(unittest.TestCase):
    def test_dead_urls_are_gone(self):
        urls = lua_urls()
        for dead, why in DEAD_URLS.items():
            self.assertNotIn(dead, urls,
                             "olu link hala kodda: %s (%s) — kullaniciya 404 gosterilir" % (dead, why))

    def test_dead_urls_not_in_config_or_docs(self):
        """Yorum satirlari aciklama amacli olabilir; KULLANILABILIR metinlerde olmamali."""
        for rel in ("script-opts/trsub.conf", "README.md", "KAYNAKLAR.md"):
            text = read(os.path.join(ROOT, rel))
            body = "\n".join(l for l in text.splitlines() if not l.lstrip().startswith("#"))
            for dead in DEAD_URLS:
                if dead.endswith("/"):        # kisaltilmis varyanti da yakala
                    continue
                self.assertNotIn(dead, body, "%s icinde kullanilabilir olu link: %s" % (rel, dead))

    def test_key_pages_point_somewhere_alive(self):
        """Anahtar/oturum istemleri calisan bir sayfaya gitmeli."""
        src = read(MAIN_LUA)
        self.assertIn('local ALTYAZIDB_KEY_PAGE = "https://altyazidb.com/index.php?do=login"', src)
        self.assertIn("ALTYAZIDB_KEY_HELP", src)
        # open_site eylemleri sabiti kullanmali, gomulu URL degil
        self.assertIn('open_url(ALTYAZIDB_KEY_PAGE)', src)
        self.assertIn('open_url(PROVIDER_SITES.anizium)', src)

    def test_anizium_web_base_matches_site(self):
        py = read(os.path.join(ROOT, "scripts", "trsub", "backend", "providers", "anizium.py"))
        self.assertIn('WEB_BASE = "https://anizium.de"', py,
                      "Anizium web tabani anizium.de olmali (x.anizium.co 500 veriyor)")
        # Yalnızca gerçek URL sabitini denetle; açıklama yorumunda eski ad geçebilir.
        self.assertNotIn('"https://x.anizium.co"', py)
        self.assertNotIn("https://x.anizium.co/", py)

    def test_provider_sites_are_https_and_unique(self):
        src = read(MAIN_LUA)
        block = src[src.index("local PROVIDER_SITES = {"):]
        block = block[:block.index("}")]
        pairs = re.findall(r'(\w+)\s*=\s*"(https://[^"]+)"', block)
        self.assertGreaterEqual(len(pairs), 10, "PROVIDER_SITES beklenenden kucuk")
        seen = set()
        for name, url in pairs:
            self.assertTrue(url.startswith("https://"), "%s http kullaniyor: %s" % (name, url))
            self.assertNotIn(url, seen, "ayni URL iki sağlayıcıda: %s" % url)
            seen.add(url)


ONLINE = os.environ.get("TRSUB_ONLINE") == "1"


@unittest.skipUnless(ONLINE, "ag testi: TRSUB_ONLINE=1 ile calistir")
class LiveUrlReachabilityTest(unittest.TestCase):
    """Istege bagli: gercek HTTP durum kodlarini kontrol eder."""

    def _status(self, url):
        import urllib.error
        import urllib.request
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (mpv-trsub link check)"})
        try:
            return urllib.request.urlopen(req, timeout=25).status
        except urllib.error.HTTPError as e:
            return e.code
        except Exception as e:                    # DNS/TLS
            return str(e)

    def test_live_urls(self):
        codes = {}
        for url in LIVE_URLS:
            code = self._status(url)
            if isinstance(code, str):          # DNS/TLS: bu agdan test edilemez
                codes[url] = "ag yok"
                continue
            self.assertNotIn(code, (404, 500), "olu link %s -> %s" % (url, code))
            codes[url] = code
        if all(v == "ag yok" for v in codes.values()):
            self.skipTest("bu ortamdan disari TLS yok; testi normal makinede calistir")

    def test_dead_urls_really_dead(self):
        code = self._status("https://altyazidb.com/profil")
        if isinstance(code, str):
            self.skipTest("bu ortamdan disari TLS yok: %s" % code)
        self.assertEqual(code, 404, "/profil beklenen 404 degil (site duzeltmis olabilir)")


if __name__ == "__main__":
    unittest.main(verbosity=2)
