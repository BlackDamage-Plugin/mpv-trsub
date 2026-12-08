#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""v1.4 arayüz özellikleri: kara liste (Bazarr mantığı) ve HI filtresi.

Bu iki özellik menüde görünür olmakla kalmamalı, GERÇEKTEN listeyi
değiştirmeli: kara listeye alınan sonuç Sonuçlar alt menüsünden düşmeli,
kara liste grubundan geri alınabilmeli; HI filtresi açıkken HI satırları
(ve "en iyi eşleşme" seçimi) HI olmayanlara kaymalı.
"""
import json
import os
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

MAIN_LUA = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                        "scripts", "trsub", "main.lua")


def _scene():
    tmp = tempfile.mkdtemp(prefix="ui14_")
    conf = os.path.join(tmp, "mpv.net")
    os.makedirs(os.path.join(conf, "script-opts"))
    os.makedirs(os.path.join(conf, "scripts", "uosc"))
    vd = os.path.join(tmp, "film")
    os.makedirs(vd)
    video = os.path.join(vd, "Inception.2010.mkv")
    with open(video, "wb") as f:
        f.write(b"\0" * 500)
    sub = os.path.join(vd, "Inception.2010.tr.srt")
    with open(sub, "w", encoding="utf-8") as f:
        f.write("1\n00:00:10,000 --> 00:00:12,000\nMerhaba\n")
    tracks = [
        {"type": "video"},
        {"type": "audio", "lang": "eng"},
        {"type": "sub", "lang": "tr", "external": True,
         "external-filename": sub, "selected": True, "id": 2},
    ]
    with open(os.path.join(conf, "script-opts", "trsub.conf"), "w", encoding="utf-8") as f:
        f.write("providers=cache\nsearch=no\nauto_search=no\n")
    props = {
        "path": video, "filename": os.path.basename(video), "media-title": "Inception (2010)",
        "container-fps": 24.0, "duration": 8000.0, "working-directory": tmp, "platform": "linux",
        "osd-width": 1568, "osd-height": 882, "mouse-pos": {"x": 800, "y": 700},
        "vid": 1, "aid": 2, "sid": 3, "track-list": tracks,
    }
    fake = H.FakeMpv(conf, props)
    L = H.build_runtime(fake)
    fake.L = L
    with open(MAIN_LUA, encoding="utf-8") as f:
        L.execute(f.read())
    for fn in fake.events.get("file-loaded", []):
        fn()
    fake.run()
    L.execute("""
function __trsub_S(fn)
  for i = 1, 60 do
    local n, v = debug.getupvalue(fn, i)
    if not n then break end
    if n == "S" then return v end
  end
end
""")
    S = L.eval("__trsub_S")(L.globals().trsub_try_next)
    assert S is not None, "S durum tablosu bulunamadi"
    return tmp, fake, L, S


def _seed(L, S, specs):
    """specs: [(score, release, hi?)] — cache sağlayıcısına sonuç koyar."""
    items = L.table()
    for i, spec in enumerate(specs, 1):
        score, rel = spec[0], spec[1]
        extra = spec[2] if len(spec) > 2 else {}
        entry = {"provider": "cache", "id": "p%d" % i, "release": rel, "title": rel,
                 "score": score, "url": "file:///does-not-exist-%d.srt" % i,
                 "page": "http://example.invalid/%d" % i, "releases": {}}
        entry.update(extra)
        items[i] = H.py_to_lua(L, entry)
    S.results = L.table()
    S.results["cache"] = L.table(status="ok", label="Yerel paket önbelleği",
                                 total=len(specs), results=items)
    S.searched = True


def _open_menu(fake, S):
    if not S.menu_open:
        fake.messages["trsub-menu"]()
        fake.run()
        opened = [c for c in fake.commands if c[:3] == ["script-message-to", "uosc", "open-menu"]]
        return json.loads(opened[-1][3])
    fake.messages["uosc-cb"](json.dumps({"type": "close"}))
    fake.messages["trsub-menu"]()
    fake.run()
    opened = [c for c in fake.commands if c[:3] == ["script-message-to", "uosc", "open-menu"]]
    if opened:
        return json.loads(opened[-1][3])
    updated = [c for c in fake.commands if c[:3] == ["script-message-to", "uosc", "update-menu"]]
    return json.loads(updated[-1][3])


def _results_group(menu):
    return next(it for it in menu["items"] if str(it.get("title", "")).startswith("Sonuçlar"))


def _find(items, pred):
    for it in items:
        if pred(it):
            return it
        if it.get("items"):
            found = _find(it["items"], pred)
            if found:
                return found
    return None


@unittest.skipUnless(_LUPA_OK, "lupa yok (CI: sonraki adimda kuruluyor)")
class BlacklistTest(unittest.TestCase):
    def setUp(self):
        self.tmp, self.fake, self.L, self.S = _scene()

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_blacklisted_result_disappears_and_comes_back(self):
        _seed(self.L, self.S, [(90, "A.part1.tr.srt"), (80, "A.part2.tr.srt"), (70, "A.part3.tr.srt")])
        menu = _open_menu(self.fake, self.S)
        row = _find(_results_group(menu)["items"],
                    lambda it: any(a.get("name") == "blacklist" for a in (it.get("actions") or [])))
        self.assertIsNotNone(row, "kara liste eylemi olan sonuç satırı yok")
        target = row["title"]
        self.fake.messages["uosc-cb"](json.dumps({"type": "activate", "value": row["value"], "action": "blacklist"}))
        self.fake.run()

        menu = _open_menu(self.fake, self.S)
        cache_group = _find(_results_group(menu)["items"],
                            lambda it: str(it.get("title", "")).startswith("Yerel paket önbelleği"))
        titles = [it.get("title") for it in cache_group.get("items", [])]
        self.assertNotIn(target, titles, "kara listeye alınan sonuç listeden düşmedi: %s" % titles)

        bl_group = _find(_results_group(menu)["items"],
                         lambda it: str(it.get("title", "")).startswith("Kara liste"))
        self.assertIsNotNone(bl_group, "Kara liste grubu yok")
        labels = " ".join(str(i.get("title")) for i in bl_group["items"])
        self.assertIn(target, labels, "kara liste girdisi etiketiyle görünmüyor: %s" % labels)
        self.assertIn("Yerel paket önbelleği", labels, "kara liste etiketinde kaynak adı yok")

        entry = bl_group["items"][0]
        self.fake.messages["uosc-cb"](json.dumps({"type": "activate", "value": entry["value"], "action": "unblacklist"}))
        self.fake.run()
        menu = _open_menu(self.fake, self.S)
        cache_group = _find(_results_group(menu)["items"],
                            lambda it: str(it.get("title", "")).startswith("Yerel paket önbelleği"))
        titles = [it.get("title") for it in cache_group.get("items", [])]
        self.assertIn(target, titles, "kara listeden çıkarılan sonuç geri gelmedi: %s" % titles)


@unittest.skipUnless(_LUPA_OK, "lupa yok (CI: sonraki adimda kuruluyor)")
class HiFilterTest(unittest.TestCase):
    def setUp(self):
        self.tmp, self.fake, self.L, self.S = _scene()

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_hi_results_hidden_and_best_shifts(self):
        _seed(self.L, self.S, [(95, "A.hi.tr.srt", {"hi": True}), (60, "A.clean.tr.srt")])
        menu = _open_menu(self.fake, self.S)
        best = next(it for it in menu["items"] if it.get("value") == "best")
        self.assertIn("95", str(best.get("hint")), "filtre kapalıyken en iyi HI sonucu olmalı: %s" % best.get("hint"))

        self.fake.messages["uosc-cb"](json.dumps({"type": "activate", "value": "toggle_hi", "action": "toggle_hi"}))
        self.fake.run()
        menu = _open_menu(self.fake, self.S)
        cache_group = _find(_results_group(menu)["items"],
                            lambda it: str(it.get("title", "")).startswith("Yerel paket önbelleği"))
        titles = [it.get("title") for it in cache_group.get("items", [])]
        self.assertEqual(titles, ["A.clean.tr.srt"], "HI satırı gizlenmedi: %s" % titles)
        best = next(it for it in menu["items"] if it.get("value") == "best")
        self.assertIn("60", str(best.get("hint")), "en iyi eşleşme HI olmayana kaymadı: %s" % best.get("hint"))


if __name__ == "__main__":
    unittest.main()
