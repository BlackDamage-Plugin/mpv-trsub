#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Sözleşme denetimleri — "sessizce ölü" hata sınıflarını kaynaktan yakalar.

2026-12-08 denetiminde bulunan gerçek hata: bazı uosc menüleri (`trsub-image`,
`trsub-history`) `callback` alanı OLMADAN açılıyordu. uosc, callback'i olmayan
menüde tıklamayı hiçbir yere göndermez; yani "Görüntü profili" (Alt+G) ve
"İzleme geçmişi" (Alt+H) menülerindeki satırlar sessizce ölüydü.

Bu dosya şunları kilitler:
  1. Açılan HER uosc menüsü `callback` taşımalı (çalışırken yakalanır).
  2. Görüntü profili menüsünün satırları gerçekten tepki vermeli.
  3. Lua 5.1 uyumu: `goto` yok.
  4. Sağlayıcı tabloları (Lua LABELS/ACTIVE_PROVIDERS/PROVIDER_SITES/DEFAULT)
     ile Python kaydı (`providers.ALL`) birebir aynı olmalı.
  5. `trsub.conf` ile Lua'daki ayar anahtarları birebir eşleşmeli
     (belgelenmemiş ayar veya ölü ayar olmamalı).
"""
import json
import os
import re
import shutil
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

try:
    import harness as H  # noqa: E402
    _LUPA_OK = True
except Exception:  # pragma: no cover
    H = None
    _LUPA_OK = False

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MAIN_LUA = os.path.join(ROOT, "scripts", "trsub", "main.lua")
CONF = os.path.join(ROOT, "script-opts", "trsub.conf")
BACKEND = os.path.join(ROOT, "scripts", "trsub", "backend")


def _read(path):
    with open(path, encoding="utf-8") as f:
        return f.read()


def _scene():
    tmp = tempfile.mkdtemp(prefix="audit_")
    conf = os.path.join(tmp, "mpv.net")
    os.makedirs(os.path.join(conf, "script-opts"))
    os.makedirs(os.path.join(conf, "scripts", "uosc"))
    vd = os.path.join(tmp, "film")
    os.makedirs(vd)
    video = os.path.join(vd, "Film.2024.mkv")
    with open(video, "wb") as f:
        f.write(b"\0" * 400)
    props = {
        "path": video, "filename": "Film.2024.mkv", "media-title": "Film (2024)",
        "duration": 5000.0, "working-directory": tmp, "platform": "linux",
        "osd-width": 1568, "osd-height": 882, "mouse-pos": {"x": 5, "y": 5},
        "vid": 1, "aid": -1, "sid": -1, "track-list": [{"type": "video"}],
    }
    with open(os.path.join(conf, "script-opts", "trsub.conf"), "w", encoding="utf-8") as f:
        f.write("providers=cache,subdl\nauto_search=no\n")
    fake = H.FakeMpv(conf, props)
    L = H.build_runtime(fake)
    fake.L = L
    L.execute(_read(MAIN_LUA))
    for fn in fake.events.get("file-loaded", []):
        fn()
    fake.run()
    fake.messages["uosc-version"]("5.13.0")   # uosc moduna geç
    fake.run()
    return tmp, fake, L


def _payloads(fake):
    out = []
    for c in fake.commands:
        if c[:3] == ["script-message-to", "uosc", "open-menu"] or \
           c[:3] == ["script-message-to", "uosc", "update-menu"]:
            try:
                out.append(json.loads(c[3]))
            except Exception:
                pass
    return out


@unittest.skipUnless(_LUPA_OK, "lupa yok")
class UoscMenuCallbackTest(unittest.TestCase):
    def setUp(self):
        self.tmp, self.fake, self.L = _scene()

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def _check_all(self):
        payloads = _payloads(self.fake)
        self.assertTrue(payloads, "hiç menü açılmadı")
        bad = [p.get("type") for p in payloads
               if p.get("type") not in (None,) and not p.get("callback")]
        self.assertFalse(bad, "callback'sız uosc menüsü (ölü tıklamalar): %s" % bad)

    def test_main_menu_and_status_have_callback(self):
        self.fake.messages["trsub-menu"]()
        self.fake.run()
        self.fake.messages["trsub-status"]()
        self.fake.run()
        self._check_all()

    def test_image_menu_has_callback(self):
        self.fake.messages["trsub-mpv"]("image_menu")
        self.fake.run()
        self._check_all()

    def test_history_menu_has_callback(self):
        self.fake.messages["trsub-mpv"]("history")
        self.fake.run()
        self._check_all()

    def test_manual_search_menu_has_callback(self):
        self.fake.messages["uosc-cb"](json.dumps({"type": "activate", "value": "manual", "action": "open_search"}))
        self.fake.run()
        self._check_all()

    def test_image_menu_rows_react(self):
        """Görüntü profili satırları gerçekten bir komut/OSD üretmeli."""
        self.fake.messages["trsub-mpv"]("image_menu")
        self.fake.run()
        menu = None
        for p in _payloads(self.fake):
            if p.get("type") == "trsub-image":
                menu = p
        self.assertIsNotNone(menu, "görüntü profili menüsü açılmadı")
        values = [it.get("value") for it in menu["items"] if it.get("value")]
        self.assertTrue(values, "görüntü profili menüsünde değerli satır yok")
        for val in values:
            before = (len(self.fake.commands), len(self.fake.osd_log))
            self.fake.messages["uosc-cb"](json.dumps({"type": "activate", "value": val,
                                                     "action": val, "keep_open": True}))
            self.fake.run()
            after = (len(self.fake.commands), len(self.fake.osd_log))
            self.assertNotEqual(before, after, "görüntü profili satırı sessiz: %s" % val)


class StaticContractTest(unittest.TestCase):
    def test_no_goto_for_lua51(self):
        src = _read(MAIN_LUA)
        self.assertIsNone(re.search(r"(?<![\w.])goto\s+[A-Za-z_]", src),
                          "Lua 5.1'de goto yok (main.lua Lua 5.1 ile çalışmalı)")

    def test_provider_tables_match_backend(self):
        src = _read(MAIN_LUA)

        def keys(name):
            m = re.search(name + r"\s*=\s*\{(.*?)\n\}", src, re.S)
            self.assertIsNotNone(m, "%s tablosu bulunamadı" % name)
            return set(re.findall(r"([a-z_][a-z0-9_]*)\s*=", m.group(1)))

        labels = keys("LABELS")
        active = keys("ACTIVE_PROVIDERS")
        sites = keys("PROVIDER_SITES")
        defaults = set(re.findall(r'"([a-z_][a-z0-9_]*)"',
                                  re.search(r"DEFAULT_PROVIDERS\s*=\s*\{(.*?)\}", src, re.S).group(1)))
        sys.path.insert(0, BACKEND)
        try:
            import providers  # noqa: E402
            names = set(providers.ALL)
        finally:
            sys.path.remove(BACKEND)
        self.assertEqual(labels, names, "Lua LABELS ile Python kaydı ayrıştı")
        self.assertEqual(active, names, "ACTIVE_PROVIDERS eksik/fazla sağlayıcı içeriyor")
        self.assertEqual(sites - names, set(), "PROVIDER_SITES'te olmayan sağlayıcı var")
        self.assertEqual(defaults - active, set(), "DEFAULT_PROVIDERS pasif sağlayıcı içeriyor")
        self.assertEqual(active - defaults, set(), "etkin sağlayıcı varsayılan listede yok")

    def test_every_option_documented(self):
        src = _read(MAIN_LUA)
        conf = _read(CONF)
        used = set(re.findall(r"\bo\.([a-z_][a-z0-9_]*)\b", src))
        documented = set(re.findall(r"^#?([a-z_][a-z0-9_]*)\s*=", conf, re.M))
        self.assertEqual(used - documented, set(),
                         "trsub.conf'ta belgelenmemiş ayar: %s" % sorted(used - documented))
        self.assertEqual(documented - used, set(),
                         "Lua'da okunmayan ölü ayar: %s" % sorted(documented - used))

    def test_every_uosc_menu_literal_has_callback(self):
        """Kaynak düzeyinde: `type = "trsub-...` menüleri callback taşımalı."""
        src = _read(MAIN_LUA)
        problems = []
        for m in re.finditer(r'type\s*=\s*"(trsub-[a-z]+)"', src):
            window = src[max(0, m.start() - 1500):m.start() + 1500]
            if "callback" not in window:
                problems.append(m.group(1))
        self.assertFalse(problems, "callback'sız menü tanımı: %s" % problems)


if __name__ == "__main__":
    unittest.main()
