#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Alt+Z (eşitlemeyi geri al) davranışı — hiç test edilmemişti.

Eşitleme sonrası mpv'ye `.synced.srt` eklenir, orijinal parça seçilir ve
sub-delay ayarlanır. Geri al, bunların HEPSİNİ eski hâline döndürmeli:
  · sentetik altyazı izini kaldır (sub-remove)
  · orijinal izi seç (sid)
  · sub-delay'i eski değerine çek
  · üretilen .synced dosyasını diskten sil
  · kullanıcıya "geri yüklendi" de
İkinci basışta sessiz kalmamalı, "geri alınacak bir şey yok" demeli.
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


@unittest.skipUnless(_LUPA_OK, "lupa yok")
class SyncUndoTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="undo_")
        conf = os.path.join(self.tmp, "mpv.net")
        os.makedirs(os.path.join(conf, "script-opts"))
        os.makedirs(os.path.join(conf, "scripts", "uosc"))
        vd = os.path.join(self.tmp, "film")
        os.makedirs(vd)
        self.video = os.path.join(vd, "Film.2024.mkv")
        with open(self.video, "wb") as f:
            f.write(b"\0" * 400)
        self.orig_sub = os.path.join(vd, "Film.2024.tr.srt")
        with open(self.orig_sub, "w", encoding="utf-8") as f:
            f.write("1\n00:00:01,000 --> 00:00:02,000\nOrijinal\n")
        self.synced = os.path.join(vd, "Film.2024.tr.synced.srt")
        with open(self.synced, "w", encoding="utf-8") as f:
            f.write("1\n00:00:03,000 --> 00:00:04,000\nEsitlenmis\n")
        props = {
            "path": self.video, "filename": "Film.2024.mkv", "duration": 3000.0,
            "working-directory": self.tmp, "platform": "linux",
            "osd-width": 1200, "osd-height": 700, "mouse-pos": {"x": 5, "y": 5},
            "vid": 1, "aid": 1, "sid": 3,
            "track-list": [
                {"type": "video"},
                {"type": "audio", "id": 1, "lang": "eng"},
                {"type": "sub", "id": 2, "lang": "tr", "external": True,
                 "external-filename": self.orig_sub},
                {"type": "sub", "id": 3, "lang": "tr", "external": True, "selected": True,
                 "external-filename": self.synced},
            ],
        }
        with open(os.path.join(conf, "script-opts", "trsub.conf"), "w", encoding="utf-8") as f:
            f.write("providers=cache\nauto_search=no\n")
        self.fake = H.FakeMpv(conf, props)
        L = H.build_runtime(self.fake)
        self.fake.L = L
        self.L = L
        with open(MAIN_LUA, encoding="utf-8") as f:
            L.execute(f.read())
        for fn in self.fake.events.get("file-loaded", []):
            fn()
        self.fake.run()
        L.execute("""
function __trsub_S(fn)
  for i = 1, 60 do
    local n, v = debug.getupvalue(fn, i)
    if not n then break end
    if n == "S" then return v end
  end
end
""")
        self.S = L.eval("__trsub_S")(L.globals().trsub_try_next)

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def _set_sync_state(self):
        S = self.S
        st = self.L.table()
        st.synced_sid = 3
        st.synced_path = self.synced
        st.orig_sid = 2
        st.orig_sub_delay = 0.75
        S.sync_state = st

    def test_undo_restores_everything(self):
        self._set_sync_state()
        self.fake.commands.clear()
        self.fake.props_set.clear()
        self.fake.osd_log.clear()
        self.fake.messages["trsub-sync-undo"]()
        self.fake.run()

        removals = [c for c in self.fake.commands if c and c[0] == "sub-remove"]
        self.assertTrue(removals, "eşitlenmiş iz kaldırılmadı (sub-remove yok)")
        self.assertIn("3", [str(x) for x in removals[-1][1:]], "yanlış iz kaldırıldı: %s" % removals[-1])

        sid_sets = [p for p in self.fake.props_set if p[0] == "sid"]
        self.assertTrue(sid_sets, "orijinal altyazı izi geri seçilmedi")
        self.assertEqual(int(sid_sets[-1][1]), 2, "sid orijinale dönmedi: %s" % (sid_sets[-1],))

        delay_sets = [p for p in self.fake.props_set if p[0] == "sub-delay"]
        self.assertTrue(delay_sets, "sub-delay geri alınmadı")
        self.assertAlmostEqual(float(delay_sets[-1][1]), 0.75, places=2)

        self.assertFalse(os.path.exists(self.synced), "üretilen .synced dosyası silinmedi")
        self.assertTrue(os.path.exists(self.orig_sub), "orijinal altyazı dosyasına dokunulmuş")
        self.assertIn("geri yüklendi", " ".join(self.fake.osd_log).lower())

    def test_resync_shifts_lines_and_readds_track(self):
        """0,5 sn kaydırma: dosya gerçekten kaymalı, iz yeniden eklenmeli."""
        self.fake.props["sid"] = 2
        self.fake.props["track-list"] = [
            {"type": "video"},
            {"type": "sub", "id": 2, "lang": "tr", "external": True,
             "selected": True, "external-filename": self.orig_sub},
        ]
        self.fake.commands.clear()
        self.fake.osd_log.clear()
        self.L.globals().trsub_resync(0.5)
        self.fake.run()
        with open(self.orig_sub, encoding="utf-8") as f:
            body = f.read()
        self.assertIn("00:00:01,500 --> 00:00:02,500", body, "satırlar 0,5 sn kaymadı: %r" % body)
        self.assertTrue([c for c in self.fake.commands if c and c[0] == "sub-remove"],
                        "eski iz kaldırılmadı")
        self.assertTrue([c for c in self.fake.commands if c and c[0] == "sub-add"],
                        "kaydırılan altyazı yeniden eklenmedi")
        self.assertIn("Kaydırıldı", " ".join(self.fake.osd_log))

    def test_undo_without_state_is_not_silent(self):
        self.S.sync_state = None
        self.fake.osd_log.clear()
        self.fake.messages["trsub-sync-undo"]()
        self.fake.run()
        text = " ".join(self.fake.osd_log)
        self.assertTrue(text.strip(), "geri alınacak şey yokken sessiz kaldı (ölü tuş)")
        self.assertIn("yok", text.lower())


if __name__ == "__main__":
    unittest.main()
