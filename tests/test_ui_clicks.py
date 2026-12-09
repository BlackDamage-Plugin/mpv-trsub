#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Alt cubuktaki butonlarin GERCEKTEN cevap verdigini dogrular.

Kapsam:
  1) Ceviri butonu -> trsub-menu mesaji -> uosc'ye open-menu (menu acilir)
     ikinci basis -> close-menu (olu buton degil, toggle calisiyor)
  2) trsub-tools-open -> arac seridi cizilir (ayrintili test: test_tool_strip.py)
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

    def _set_uosc_menu_type(self, val):
        self.fake.props["user-data/uosc/menu/type"] = val
        for fn in list(self.fake.observers.get("user-data/uosc/menu/type", [])):
            fn("user-data/uosc/menu/type", val)

    def test_translate_button_recovers_from_desynced_uosc_state(self):
        """uosc menusu disaridan kapandiysa (ornek: kayip close), buton yine acmali."""
        self.fake.messages["trsub-menu"]()
        self.fake.run()
        self._set_uosc_menu_type("trsub-menu")
        self._set_uosc_menu_type("")
        self.fake.commands.clear()
        self.fake.messages["trsub-menu"]()
        self.fake.run()
        opened = [c for c in self._uosc_msgs() if c[2] == "open-menu"]
        self.assertTrue(opened, "uosc menu kapali iken buton menuyu acmadi (desync)")

    def test_translate_button_opens_when_history_menu_is_open(self):
        """trsub-history acikken ceviri butonuna basinca trsub-menu acilmali."""
        self.fake.messages["trsub-mpv"]("history")
        self.fake.run()
        self._set_uosc_menu_type("trsub-history")
        self.fake.commands.clear()
        self.fake.messages["trsub-menu"]()
        self.fake.run()
        opened = [c for c in self._uosc_msgs() if c[2] == "open-menu"]
        self.assertTrue(opened, "trsub-history acikken ceviri butonu ana menuyu acmadi")
        payload = json.loads(opened[-1][3])
        self.assertEqual(payload.get("type"), "trsub-menu")

    def test_search_close_does_not_force_reopen_menu(self):
        """Arama paleti Esc/dis tikla kapaninca trsub-menu zorla geri acilmamali."""
        self.fake.messages["trsub-menu"]()
        self.fake.run()
        self._set_uosc_menu_type("trsub-search")
        self._set_uosc_menu_type("")
        self.fake.commands.clear()
        self.fake.messages["uosc-search-cb"](json.dumps({"type": "close"}))
        self.fake.run()
        opened = [c for c in self._uosc_msgs() if c[2] == "open-menu"]
        self.assertFalse(opened, "arama paleti kapaninca menu zorla geri acildi")

    def test_sync_message_does_not_error(self):
        """Alt cubuktaki trsub-sync butonu Lua HATASI vermemeli ve kullaniciya cevap vermeli."""
        self.assertIn("trsub-sync", self.fake.messages, "trsub-sync isleyicisi kayitli degil")
        self.fake.osd_log.clear()
        self.fake.commands.clear()
        self.fake.messages["trsub-sync"]()
        self.fake.run()
        self.assertTrue(self.fake.osd_log or self.fake.commands,
                        "trsub-sync ne komut uretti ne kullaniciya mesaj gosterdi")

    def test_sync_undo_message_does_not_error(self):
        """Alt cubuktaki trsub-sync-undo butonu Lua HATASI vermemeli ve cevap vermeli."""
        self.assertIn("trsub-sync-undo", self.fake.messages, "trsub-sync-undo isleyicisi kayitli degil")
        self.fake.osd_log.clear()
        self.fake.messages["trsub-sync-undo"]()
        self.fake.run()
        self.assertTrue(self.fake.osd_log, "trsub-sync-undo hic OSD mesaji uretmedi")

    def test_tools_open_message_draws_strip(self):
        """Alt cubuktaki ↻ butonuna sag tik (trsub-tools-open) serit cizmeli."""
        self.assertIn("trsub-tools-open", self.fake.messages,
                      "trsub-tools-open isleyicisi kayitli degil (sag tik olu)")
        self.fake.overlay_data.clear()
        self.fake.messages["trsub-tools-open"]()
        self.fake.run()
        self.assertTrue(self.fake.overlay_data and self.fake.overlay_data[-1],
                        "arac seridi cizilmedi")
        self.assertNotIn("attempt to call", str(self.fake.overlay_data[-1]))

    def test_control_buttons_shift_and_restore(self):
        """Alt cubuktaki kaydirma/geri yukleme dugmeleri (trsub-control) calismali."""
        self.assertIn("trsub-control", self.fake.messages, "trsub-control isleyicisi kayitli degil")
        for action in ("minus", "plus", "big_minus", "big", "restore"):
            self.fake.osd_log.clear()
            self.fake.messages["trsub-control"](action)
            self.fake.run()
            self.assertTrue(self.fake.osd_log, f"trsub-control {action} cevap vermedi")


if __name__ == "__main__":
    unittest.main(verbosity=2)
