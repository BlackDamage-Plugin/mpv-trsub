#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Alt cubuktaki butonlarin GERCEKTEN cevap verdigini dogrular.

Kapsam:
  1) Ceviri butonu -> trsub-menu mesaji -> uosc'ye open-menu (menu acilir)
     ikinci basis -> close-menu (olu buton degil, toggle calisiyor)
  2) trsub-tools-open -> arac paneli cizilir
  3) trsub-sync-toggle -> esitleme yolu tetiklenir
"""
import json
import os
import shutil
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

# CI'da `lupa` bir sonraki adimda kuruluyor; yoksa bu dosya koleksiyonu
# bozmasin diye tumune skip veriyoruz (harness testi ayri adimda kosuyor).
try:
    import harness as H  # noqa: E402
    _LUPA_OK = True
except Exception as _exc:  # pragma: no cover
    H = None
    _LUPA_OK = False
    _LUPA_ERR = str(_exc)


def _make_scene(with_uosc=True):
    tmp = tempfile.mkdtemp(prefix="uiclicks_")
    conf = os.path.join(tmp, "mpv.net")
    os.makedirs(os.path.join(conf, "script-opts"))
    if with_uosc:
        # GERCEK kurulumda uosc scripts/uosc altinda kurulu -> UOSC_ACTIVE true
        os.makedirs(os.path.join(conf, "scripts", "uosc"))
    vd = os.path.join(tmp, "film")
    os.makedirs(vd)
    video = os.path.join(vd, "Inception.2010.mkv")
    with open(video, "wb") as f:
        f.write(b"\0" * 500)
    sub = os.path.join(vd, "Inception.2010.tr.srt")
    with open(sub, "w", encoding="utf-8") as f:
        f.write("1\n00:00:10,000 --> 00:00:12,000\nMerhaba\n")
    with open(os.path.join(conf, "script-opts", "trsub.conf"), "w", encoding="utf-8") as f:
        f.write("providers=cache\nauto_search=no\n")
    props = {
        "path": video, "filename": os.path.basename(video), "media-title": "Inception (2010)",
        "container-fps": 24.0, "duration": 8000.0, "working-directory": tmp, "platform": "linux",
        "osd-width": 1568, "osd-height": 882, "mouse-pos": {"x": 800, "y": 700},
        "vid": 1, "aid": 2, "sid": 3,
        "track-list": [
            {"type": "video"}, {"type": "audio", "lang": "eng"},
            {"type": "sub", "lang": "tr", "external": True, "external-filename": sub,
             "selected": True, "id": 2},
        ],
    }
    fake = H.FakeMpv(conf, props)
    L = H.build_runtime(fake)
    L.execute(open(os.path.join(H.MPV_SCRIPT_DIR, "trsub", "main.lua"), encoding="utf-8").read())
    for fn in fake.events.get("file-loaded", []):
        fn()
    fake.run()
    return tmp, fake, L


@unittest.skipUnless(_LUPA_OK, "lupa yok (CI: sonraki adimda kuruluyor)")
class UiClicksTest(unittest.TestCase):
    def setUp(self):
        self.tmp, self.fake, self.L = _make_scene()

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def _uosc_msgs(self):
        return [c for c in self.fake.commands if c[:2] == ["script-message-to", "uosc"]]

    def test_translate_button_opens_menu(self):
        """Ceviri butonu menuyu ACMALI (kullanici 'basilmiyor' dedi)."""
        self.assertIn("trsub-menu", self.fake.messages, "trsub-menu isleyicisi kayitli degil")
        self.fake.commands.clear()
        self.fake.messages["trsub-menu"]()
        self.fake.run()
        opened = [c for c in self._uosc_msgs() if c[2] == "open-menu"]
        self.assertTrue(opened, "ceviri butonu menuyu acmadi; komutlar: %s" % (self.fake.commands,))
        payload = json.loads(opened[-1][3])
        self.assertEqual(payload.get("type"), "trsub-menu")
        self.assertGreater(len(payload.get("items", [])), 0, "menu bos")

    def test_translate_button_toggles_closed(self):
        """Ikinci basis menuyu kapatmali - olu buton olmamali."""
        self.fake.messages["trsub-menu"]()
        self.fake.run()
        self.fake.commands.clear()
        self.fake.messages["trsub-menu"]()
        self.fake.run()
        closed = [c for c in self._uosc_msgs() if c[2] == "close-menu"]
        self.assertTrue(closed, "ikinci basis menuyu kapatmadi (olu buton)")

    def test_tools_panel_renders(self):
        """Sag tik paneli gercekten cizilmeli."""
        self.fake.overlay_data.clear()
        self.fake.messages["trsub-tools-open"]()
        self.fake.run()
        self.assertTrue(any(len(o or "") > 50 for o in self.fake.overlay_data),
                        "sag tik arac paneli cizilmedi")

    def test_tools_panel_does_not_freeze(self):
        """Panel acilip kapanabilmeli; ikinci sag tik kapatsin."""
        self.fake.messages["trsub-tools-open"]()
        self.fake.run()
        first = [o for o in self.fake.overlay_data if o]
        self.fake.messages["trsub-tools-open"]()
        self.fake.run()
        self.assertIn(None, self.fake.overlay_data, "ikinci sag tik paneli kapatmadi (donma)")

    def test_sync_toggle_does_not_error(self):
        """Sol tik (otomatik esitle) Lua HATASI vermemeli ve kullaniciya cevap vermeli.

        v1.2.6'da bu yol `sync_active_subtitle` henuz nil iken cagrildigi icin
        Lua hatasi veriyordu -> butona basinca hicbir sey olmuyordu.
        """
        self.fake.osd_log.clear()
        self.fake.commands.clear()
        self.fake.messages["trsub-sync-toggle"]()   # Lua hatasi firlatirsa test patlar
        self.fake.run()
        self.assertTrue(self.fake.osd_log or self.fake.commands,
                        "sol tik ne komut uretti ne kullaniciya mesaj gosterdi (sessiz olu buton)")

    def test_tools_panel_multiline_ass_events(self):
        """draw_tools() her \\pos(...) cizimini yeni satir (\\n) ile ayirmali ve ikonlarda \\an5 kullanmali."""
        self.fake.overlay_data.clear()
        self.fake.messages["trsub-tools-open"]()
        self.fake.run()
        drawn = [o for o in self.fake.overlay_data if o and "\\pos(" in o]
        self.assertTrue(drawn, "arac paneli ASS verisi uretmedi")
        ass = drawn[-1]
        lines = [ln for ln in ass.split("\n") if ln.strip()]
        # 1 arka plan + 9 arac ikonu = en az 10 ayri ASS satiri
        self.assertGreaterEqual(len(lines), 10, f"ASS olaylari \\n ile ayrilmamis: {len(lines)} satir")
        for ln in lines:
            self.assertEqual(ln.count("\\pos("), 1, f"tek ASS satirinda birden fazla \\pos var: {ln[:120]}")
        icon_lines = [ln for ln in lines[1:] if "\\p1}" in ln]
        self.assertGreaterEqual(len(icon_lines), 9)
        for ln in icon_lines:
            self.assertIn("\\an5\\", ln, f"ikon cizimi \\an5 ile ortalanmamis: {ln[:80]}")

    def test_menu_and_tools_mutually_exclusive(self):
        """Menu acilinca arac paneli kapanmali; arac paneli acilinca uosc menusu kapanmali."""
        self.fake.messages["trsub-tools-open"]()
        self.fake.run()
        self.fake.overlay_data.clear()
        self.fake.messages["trsub-menu"]()
        self.fake.run()
        self.assertIn(None, self.fake.overlay_data, "menu acilinca acik arac paneli kapatilmadi")

        self.fake.commands.clear()
        self.fake.messages["trsub-tools-open"]()
        self.fake.run()
        closed = [c for c in self._uosc_msgs() if c[2] == "close-menu"]
        self.assertTrue(closed, "arac paneli acilinca uosc menusu kapatilmadi")

    def test_local_sub_row_readable_on_highlight(self):
        """Indirilen altyazi satiri beyaz secim cubugunda okunaksiz sabit \\1c rengi tasimamali."""
        self.fake.commands.clear()
        self.fake.messages["trsub-menu"]()
        self.fake.run()
        opened = [c for c in self._uosc_msgs() if c[2] == "open-menu"]
        self.assertTrue(opened)
        payload = json.loads(opened[-1][3])
        local_rows = [it for it in payload.get("items", []) if str(it.get("value", "")).startswith("local_")]
        self.assertTrue(local_rows, "indirilen yerel altyazi satiri menude gorunmedi")
        for row in local_rows:
            self.assertNotIn("\\1c&H", row.get("ass_safe_title", ""),
                             "yerel altyazi satirinda beyaz secim cubugunu bozan sabit \\1c rengi var")


if __name__ == "__main__":
    unittest.main(verbosity=2)
