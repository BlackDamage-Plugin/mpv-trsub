#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Sağlayıcı sözleşmesi: her modül aynı arayüzü uygular ve ağ hatasında çökmez.

Gerçek ağ olmadan (sahte http) 16 sağlayıcı, film/dizi/anime sorgularıyla
denenir. Beklenen: ya sonuç listesi, ya `ProviderError`/`SkipProvider`;
başka istisna = kullanıcıya "bilinmeyen hata" olarak yansıyan çökme.
"""
import inspect
import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BACKEND = os.path.join(ROOT, "scripts", "trsub", "backend")
sys.path.insert(0, BACKEND)

import core  # noqa: E402
from providers import ALL  # noqa: E402
from trsub import parse_media  # noqa: E402


class FailingHttp:
    """Tüm ağ çağrılarında ProviderError fırlatan sahte istemci."""

    def _fail(self, *a, **k):
        raise core.ProviderError("ağ yok")

    get = post = get_json = get_text = download = _fail


MEDIA = {
    "film": {"filename": "Inception.2010.1080p.BluRay.x264-YTS.mp4", "path": "/tmp/x.mp4", "dir": "/tmp"},
    "dizi": {"filename": "Severance.S02E07.1080p.WEB.H264-SuccessfulCrab.mkv", "path": "/tmp/x.mkv", "dir": "/tmp"},
    "anime": {"filename": "[SubsPlease] Frieren - 05 (1080p).mkv", "path": "/tmp/f.mkv", "dir": "/tmp"},
}


class ProviderContractTest(unittest.TestCase):
    def test_interface(self):
        self.assertTrue(ALL, "sağlayıcı kaydı boş")
        for name in ALL:
            mod = __import__("providers." + name, fromlist=["x"])
            self.assertEqual(getattr(mod, "NAME", None), name, "%s: NAME uyuşmuyor" % name)
            self.assertTrue(str(getattr(mod, "LABEL", "")).strip(), "%s: LABEL boş" % name)
            for fn in ("search", "download"):
                f = getattr(mod, fn, None)
                self.assertTrue(callable(f), "%s: %s yok" % (name, fn))
                self.assertEqual(len(inspect.signature(f).parameters), 3,
                                 "%s.%s imzası (http, item/q, cfg) olmalı" % (name, fn))

    def test_search_does_not_crash_without_network(self):
        problems = []
        for label, media in MEDIA.items():
            q = parse_media(media)
            for name in ALL:
                mod = __import__("providers." + name, fromlist=["x"])
                try:
                    result = mod.search(FailingHttp(), q, {})
                    if not isinstance(result, list):
                        problems.append("%s/%s: liste dönmedi (%r)" % (name, label, type(result)))
                except (core.ProviderError, core.SkipProvider):
                    continue
                except Exception as exc:  # çökme = kullanıcıya "bilinmeyen hata"
                    problems.append("%s/%s: %s: %s" % (name, label, type(exc).__name__, exc))
        self.assertFalse(problems, "ağ yokken beklenmeyen istisnalar:\n  " + "\n  ".join(problems))


if __name__ == "__main__":
    unittest.main()
