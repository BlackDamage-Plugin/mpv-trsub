#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Alt cubuktaki ↻ butonuna SAG TIK -> arac seridi gercekten calisiyor mu?

README (Kullanim tablosu) ve uosc.conf su davranisi belgeliyor:
  "Alt cubuktaki ↻ senkron butonuna SAG TIK -> imlecin hemen ustunde 7 butonlu
   arac paneli acilir ... tıkla calistir, sag tik / Esc kapat, 1-7 tuslari
   siradaki araci calistirir. Ayni butona sol tik = otomatik esitle"

Bu davranis bir ara koddan dusmustu (README'de var, main.lua'da yoktu) ve
TrsubHoldButton yalnizca sol tiki bagladigi icin sag tik tamamen olu bir
butondu. Bu test sozlesmeyi kilitler:
  * trsub-tools-open mesaji seridi cizer (ASS vektor cizim)
  * serit imlecin USTUNDE, ekran icinde, butona gore yatay ortali
  * acilis y'sine sabit (fareyi takip etmez, yoksa imlec butona binemez)
  * hover vurgusu + arac adi etiketi cizilir
  * 1-7 tuslari araclari gercekten calistirir (0,5 sn geri -> .bak yazilir)
  * "klasor ac" / "sil" serit butonlari kullanici istegiyle YOK (menu de durur)
  * Esc kapatir, zorunlu tus baglamalari temizlenir
  * uosc'nin TrsubHoldButton'u sag tikta trsub-tools-open gonderir
"""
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
except Exception as _exc:  # pragma: no cover
    H = None
    _LUPA_OK = False
    _LUPA_ERR = str(_exc)

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SYNC_HOLDER = os.path.join(ROOT, "scripts", "uosc", "elements", "TrsubHoldButton.lua")


def _scene(mouse=(800, 700), with_sub=True):
    tmp = tempfile.mkdtemp(prefix="toolstrip_")
    conf = os.path.join(tmp, "mpv.net")
    os.makedirs(os.path.join(conf, "script-opts"))
    os.makedirs(os.path.join(conf, "scripts", "uosc"))
    vd = os.path.join(tmp, "film")
    os.makedirs(vd)
    video = os.path.join(vd, "The.Matrix.1999.mkv")
    with open(video, "wb") as f:
        f.write(b"\0" * 1000)
    tracks = [{"type": "video"}, {"type": "audio", "lang": "eng"}]
    sub = None
    if with_sub:
        sub = os.path.join(vd, "The.Matrix.1999.tr.srt")
        with open(sub, "w", encoding="utf-8") as f:
            f.write("1\n00:00:10,000 --> 00:00:12,000\nMerhaba\n")
        tracks.append({"type": "sub", "lang": "tr", "external": True,
                       "external-filename": sub, "selected": True, "id": 2})
    with open(os.path.join(conf, "script-opts", "trsub.conf"), "w", encoding="utf-8") as f:
        f.write("providers=cache\nauto_search=no\n")
    props = {
        "path": video, "filename": "The.Matrix.1999.mkv", "media-title": "The Matrix (1999)",
        "container-fps": 23.976, "duration": 8000.0, "working-directory": tmp, "platform": "linux",
        "osd-width": 1600, "osd-height": 900, "mouse-pos": {"x": mouse[0], "y": mouse[1]},
        "vid": 1, "aid": 2, "sid": 3, "track-list": tracks,
    }
    fake = H.FakeMpv(conf, props)
    L = H.build_runtime(fake)
    with open(os.path.join(ROOT, "scripts", "trsub", "main.lua"), encoding="utf-8") as f:
        L.execute(f.read())
    for fn in fake.events.get("file-loaded", []):
        fn()
    fake.run()
    return tmp, vd, sub, fake, L


@unittest.skipUnless(_LUPA_OK, "lupa yok (CI: sonraki adimda kuruluyor)")
class ToolStripTest(unittest.TestCase):
    def setUp(self):
        self.tmp, self.vd, self.sub, self.fake, self.L = _scene()
        self.fake.overlay_data.clear()

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def _open(self):
        self.fake.messages["trsub-tools-open"]()
        self.fake.run()
        geo = self.L.globals().trsub_tools__geometry_snapshot()
        return int(geo.x), int(geo.y), int(geo.total_w)

    def _button_x(self, i):
        return int(str(self.L.globals().trsub_tools__button_x(i)))

    def _hover(self, x, y):
        self.fake.props["mouse-pos"] = {"x": x, "y": y}
        for fn in self.fake.observers.get("mouse-pos", []):
            fn("mouse-pos", H.py_to_lua(self.L, self.fake.props["mouse-pos"]))

    def _hover_index(self):
        self.L.execute("""
_G.__tool_hover = function()
  local f = _G.trsub_tools__run
  for i = 1, 40 do
    local n, v = debug.getupvalue(f, i)
    if not n then break end
    if n == "tool_state" then return v and v.hover end
  end
end
""")
        return self.L.eval("__tool_hover()")

    def test_message_draws_strip(self):
        self._open()
        self.assertTrue(self.fake.overlay_data, "arac seridi hic cizilmedi")
        raw = self.fake.overlay_data[-1]
        # 7 arac kutusu + 1 serit arka plani
        self.assertGreaterEqual(raw.count("\\p1"), 8, "7 arac kutusu ASS vektor olarak cizilmedi")
        self.assertIn("\\pos(", raw)

    def test_strip_is_above_cursor_and_inside_screen(self):
        mx, my = 800, 700
        gx, gy, gw = self._open()
        self.assertLess(gy + 42, my, "serit imlecin ALTINA cizildi (imlec butona binemez)")
        self.assertGreaterEqual(gy, 10, "serit ekran disina tasmis")
        self.assertLessEqual(gx + gw, 1600 - 10, "serit sagdan tasmis")
        self.assertGreaterEqual(gx, 10, "serit soldan tasmis")
        # butona gore yatay ortali olmali
        self.assertLessEqual(abs((gx + gw / 2) - mx), gw / 2 + 2)

    def test_overlay_geometry_inside_screen(self):
        """ASS \an7 + \pos(0,0) kullanan cizimlerin tum noktalari ekran icinde olmali."""
        for mouse in ((20, 30), (1590, 880), (800, 700), (4, 4)):
            tmp, vd, sub, fake, L = _scene(mouse=mouse)
            try:
                fake.overlay_data.clear()
                fake.messages["trsub-tools-open"]()
                fake.run()
                raw = fake.overlay_data[-1]
                # Her vektor cizimi \an7 (sol-ust referans) tasimali; yoksa ASS
                # varsayilani (\an2) kutulari kaydirir ve serit ekrandan tasar.
                for event in raw.split("\n"):
                    if "\\p1" in event or "p1}" in event:
                        self.assertIn("\\an7", event,
                                      "vektor ciziminde \\an7 yok (kutular kayar): %s" % event)
                for event in raw.split("\n"):
                    if "\\an7" not in event and "an7" not in event:
                        continue
                    if "\\p1" not in event and "p1" not in event:
                        continue
                    nums = [int(n) for n in re.findall(r"-?\d+", event.split("}", 1)[1] if "}" in event else event)]
                    # sadece cizim komutundaki koordinatlar (m/l ile ayrilmis)
                    body = re.split(r"\\p1\}?", event)[-1]
                    pairs = re.findall(r"(-?\d+)\s+(-?\d+)", body)
                    for px, py in pairs:
                        self.assertGreaterEqual(int(px), 0, "cizim soldan tasdi: %s" % event)
                        self.assertLessEqual(int(px), 1600, "cizim sagdan tasdi: %s" % event)
                        self.assertGreaterEqual(int(py), 0, "cizim ustten tasdi: %s" % event)
                        self.assertLessEqual(int(py), 900, "cizim alttan tasdi: %s" % event)
            finally:
                shutil.rmtree(tmp, ignore_errors=True)

    def test_strip_does_not_follow_cursor(self):
        gx1, gy1, _ = self._open()
        self._hover(800, 520)
        gx2, gy2, _ = self.L.globals().trsub_tools__geometry_snapshot(), None, None
        geo = self.L.globals().trsub_tools__geometry_snapshot()
        self.assertEqual((gx1, gy1), (int(geo.x), int(geo.y)),
                         "serit fareyi takip ediyor; acilis y'sine sabitlenmeli")

    def test_hover_highlight_and_label(self):
        gx, gy, gw = self._open()
        bx = self._button_x(3)
        self._hover(bx + 10, gy + 20)
        self.assertEqual(self._hover_index(), 3, "fare uzerindeki arac secilmedi")
        raw = self.fake.overlay_data[-1]
        self.assertIn("2F4A38", raw, "hover vurgusu cizilmedi")
        self.assertIn("\\an2", raw, "hover etiketi cizilmedi")
        self._hover(bx, gy + 400)   # seridin cok alti
        self.assertIsNone(self._hover_index(), "serit disindaki fare arac secmemeli")
        self.assertNotIn("2F4A38", self.fake.overlay_data[-1], "serit disinda vurgu kalmamali")

    def test_number_keys_run_tools(self):
        self._open()
        self.fake.osd_log.clear()
        self.fake.forced["trsub-tool-1"][1]()   # otomatik esitleme yolu tetiklenir
        self.fake.run()
        self.assertTrue(self.fake.osd_log, "1 tusu hicbir sey yapmadi")
        self.assertTrue(any("eşit" in m.lower() or "esit" in m.lower() for m in self.fake.osd_log),
                        "1 tusu esitleme yolunu tetiklemedi: %s" % (self.fake.osd_log,))

    def test_number_key_shift_creates_backup(self):
        self._open()
        baks = [f for f in os.listdir(self.vd) if f.endswith(".bak")]
        self.assertFalse(baks, "baslangicta .bak olmamali")
        self.fake.forced["trsub-tool-3"][1]()   # 0,5 sn geri
        self.fake.run()
        baks = [f for f in os.listdir(self.vd) if f.endswith(".bak")]
        self.assertTrue(baks, "3. arac (0,5 sn geri) dosyayi kaydirmadi (yedek yok)")

    def test_mouse_click_hits_button(self):
        gx, gy, gw = self._open()
        b3 = self._button_x(3)
        self._hover(b3 + 10, gy + 20)
        self.fake.forced["trsub-t-click"][1]()
        self.fake.run()
        self.assertTrue([f for f in os.listdir(self.vd) if f.endswith(".bak")],
                        "fare ile 3. araca tiklamak kaydirma yapmadi")

    def test_click_outside_closes(self):
        gx, gy, gw = self._open()
        self._hover(gx + 5, gy + 400)
        self.fake.forced["trsub-t-click"][1]()
        self.fake.run()
        self.assertFalse([k for k in self.fake.forced if k.startswith("trsub-tool-")],
                         "serit disina tiklamak seridi kapatmadi")

    def test_escape_closes_and_cleans_bindings(self):
        self._open()
        self.assertTrue([k for k in self.fake.forced if k.startswith("trsub-tool-")],
                        "serit acilinca 1-9 tus baglamalari yok")
        self.fake.forced["trsub-tool-esc"][1]()
        left = [k for k in self.fake.forced if k.startswith("trsub-tool-") or k == "trsub-t-click"]
        self.assertFalse(left, "Esc sonrasi zorunlu tus baglamalari kaldi: %s" % left)

    def test_toggle_closes(self):
        self._open()
        self.fake.messages["trsub-tools-open"]()   # ikinci kez = kapat
        left = [k for k in self.fake.forced if k.startswith("trsub-tool-")]
        self.assertFalse(left, "serit ikinci acilis isteginde kapanmadi")


class TrsubHoldButtonRightClickTest(unittest.TestCase):
    """uosc tarafi: sag tik trsub-tools-open gondermeli (yoksa serit acilmaz)."""

    def test_secondary_click_is_bound(self):
        with open(SYNC_HOLDER, encoding="utf-8") as f:
            src = f.read()
        self.assertIn("secondary_click", src,
                      "TrsubHoldButton sag tiki baglamiyor -> arac seridi olu buton")
        self.assertIn("trsub-tools-open", src,
                      "TrsubHoldButton sag tikta trsub-tools-open gondermiyor")
        # render() icinde baglanmis olmali (cursor zone'lari her render'da kurulur)
        render = src[src.index("function TrsubHoldButton:render()"):]
        self.assertIn("secondary_click", render.split("function TrsubHoldButton:destroy")[0])


if __name__ == "__main__":
    unittest.main(verbosity=2)
