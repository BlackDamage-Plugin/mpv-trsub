#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Uçtan uca İNDİRME testleri — gerçek backend, gerçek dosya, sahte mpv.

Diğer menü testleri indirmeyi hep başarısız yola sokuyordu (file:// yok).
Burada `cache` sağlayıcısı gerçek bir önbellek paketinden altyazı bulur,
backend onu indirir, mpv'ye `sub-add ... select` gider ve dosya videonun
yanına `<video>.tr.srt` olarak yazılır. Yani "mutlu yol" ilk kez uçtan uca
doğrulanıyor:

  1. arama → indirme → yükleme → dosya adı → puan kaydı → İndirilenler satırı
  2. var olan dosyanın üzerine yazmama (koruma)
  3. otomatik yükseltme (auto_upgrade): zayıf altyazı indirildikten sonra
     belirgin daha iyi sonuç çıkınca bir kez yükseltir
  4. eşik altı otomatik eşitleme (auto_sync_below): puan düşükse eşitleme
     tetiklenir (çökme yok)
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
SUB_TEXT = "1\n00:00:05,000 --> 00:00:07,000\nMerhaba\n"


def _scene(conf_extra="", packs=None):
    tmp = tempfile.mkdtemp(prefix="e2e_")
    conf = os.path.join(tmp, "mpv.net")
    os.makedirs(os.path.join(conf, "script-opts"))
    os.makedirs(os.path.join(conf, "scripts", "uosc"))
    vd = os.path.join(tmp, "dizi")
    os.makedirs(vd)
    video = os.path.join(vd, "Show.S01E02.1080p.WEB-DL.mkv")
    with open(video, "wb") as f:
        f.write(b"\0" * 500)
    for pid, filename in (packs or [("show-a", "Show.S01E02.tr.srt")]):
        d = os.path.join(conf, "trsub_cache", "packs", pid)
        os.makedirs(d)
        with open(os.path.join(d, "meta.json"), "w", encoding="utf-8") as f:
            json.dump({"title": "Show", "season": 1, "provider": "e2e"}, f)
        with open(os.path.join(d, filename), "w", encoding="utf-8") as f:
            f.write(SUB_TEXT)
    with open(os.path.join(conf, "script-opts", "trsub.conf"), "w", encoding="utf-8") as f:
        f.write("providers=cache\nauto_search=no\n" + conf_extra)
    props = {
        "path": video, "filename": "Show.S01E02.1080p.WEB-DL.mkv", "media-title": "Show",
        "duration": 2400.0, "working-directory": tmp, "platform": "linux",
        "osd-width": 1568, "osd-height": 882, "mouse-pos": {"x": 5, "y": 5},
        "vid": 1, "aid": -1, "sid": -1, "track-list": [{"type": "video"}],
    }
    fake = H.FakeMpv(conf, props)
    L = H.build_runtime(fake)
    fake.L = L
    with open(MAIN_LUA, encoding="utf-8") as f:
        L.execute(f.read())
    for fn in fake.events.get("file-loaded", []):
        fn()
    fake.run()
    fake.messages["uosc-version"]("5.13.0")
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
    return tmp, conf, fake, L, S


def _menu(fake, S=None, expect_results=True):
    """Menüyü açar; arama henüz bitmediyse kapat-aç yapıp tazeler."""
    def _last():
        for c in reversed(fake.commands):
            if c[:3] == ["script-message-to", "uosc", "open-menu"]:
                return json.loads(c[3])
        return None

    for _ in range(4):
        if S is not None and S.menu_open:
            fake.messages["trsub-menu"]()   # kapat
            fake.run()
        fake.messages["trsub-menu"]()       # aç
        fake.run()
        menu = _last()
        if menu is None:
            continue
        if not expect_results:
            return menu
        if any(str(i.get("title", "")).startswith("Sonuçlar") for i in menu["items"]):
            return menu
    return _last()


def _find(items, pred):
    for it in items:
        if pred(it):
            return it
        if it.get("items"):
            r = _find(it["items"], pred)
            if r:
                return r
    return None


def _sub_files(folder):
    return sorted(f for f in os.listdir(folder) if f.endswith((".srt", ".ass", ".vtt")))


@unittest.skipUnless(_LUPA_OK, "lupa yok")
class EndToEndDownloadTest(unittest.TestCase):
    def setUp(self):
        self.tmp, self.conf, self.fake, self.L, self.S = _scene()

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def _video_dir(self):
        return os.path.join(self.tmp, "dizi")

    def test_search_download_and_load(self):
        menu = _menu(self.fake, self.S)
        self.assertIsNotNone(menu, "menü açılmadı")
        cache = _find(menu["items"], lambda it: str(it.get("title", "")).startswith("Yerel paket önbelleği"))
        self.assertIsNotNone(cache, "önbellek sonucu menüde yok")
        row = cache["items"][0]
        self.fake.messages["uosc-cb"](json.dumps({"type": "activate", "value": row["value"]}))
        self.fake.run()

        text = " ".join(self.fake.osd_log)
        self.assertIn("yüklendi", text, "indirme başarı OSD'si yok: %s" % self.fake.osd_log)
        adds = [c for c in self.fake.commands if c and c[0] == "sub-add"]
        self.assertTrue(adds, "mpv'ye sub-add gönderilmedi")
        self.assertEqual(adds[-1][1], os.path.join(self._video_dir(), "Show.S01E02.1080p.WEB-DL.tr.srt"),
                         "altyazı videonun yanına <video>.tr.srt olarak yazılmadı")
        self.assertIn("select", adds[-1])
        self.assertEqual(adds[-1][4], "tr", "altyazı dili tr olarak eklenmedi")

        self.assertEqual(_sub_files(self._video_dir()),
                         ["Show.S01E02.1080p.WEB-DL.tr.srt"], "diske yazılan dosya adı yanlış")

        # puan hafızası: yükseltme karşılaştırması için kaydedilmeli
        extras_path = os.path.join(self.conf, "trsub_extras.json")
        self.assertTrue(os.path.exists(extras_path), "extras dosyası yazılmadı")
        with open(extras_path, encoding="utf-8") as f:
            extras = json.load(f)
        scores = extras.get("scores") or {}
        self.assertTrue(scores, "indirme sonrası puan kaydı yok")
        self.assertGreater(max(scores.values()), 0, "puan 0 kaydedilmiş")

        # dosya mpv'de "yüklü" görününce İndirilenler satırı çıkmalı
        self.fake.props["track-list"] = [
            {"type": "video"},
            {"type": "sub", "lang": "tr", "external": True, "selected": True, "id": 2,
             "external-filename": os.path.join(self._video_dir(), "Show.S01E02.1080p.WEB-DL.tr.srt")},
        ]
        menu = _menu(self.fake, self.S)
        dl = _find(menu["items"], lambda it: str(it.get("title", "")).startswith("İndirilenler"))
        self.assertIsNotNone(dl, "İndirilenler satırı yok")
        self.assertIn("(1)", str(dl.get("title")))
        self.assertTrue(dl["items"][0]["value"].startswith("local_"), "yerel satır anahtarı local_ değil")

    def test_existing_file_is_not_overwritten(self):
        target = os.path.join(self._video_dir(), "Show.S01E02.1080p.WEB-DL.tr.srt")
        with open(target, "w", encoding="utf-8") as f:
            f.write("ESKI ICERIK\n")
        menu = _menu(self.fake, self.S)
        cache = _find(menu["items"], lambda it: str(it.get("title", "")).startswith("Yerel paket önbelleği"))
        self.fake.messages["uosc-cb"](json.dumps({"type": "activate", "value": cache["items"][0]["value"]}))
        self.fake.run()
        with open(target, encoding="utf-8") as f:
            self.assertEqual(f.read(), "ESKI ICERIK\n", "var olan altyazının üzerine yazıldı")
        files = _sub_files(self._video_dir())
        self.assertGreaterEqual(len(files), 2, "yeni altyazı farklı adla kaydedilmedi: %s" % files)

    def test_auto_upgrade_between_candidates(self):
        """Zayıf altyazı indirildikten sonra daha iyi aday bir kez yükseltilir."""
        shutil.rmtree(self.conf and os.path.join(self.conf, "trsub_cache"), ignore_errors=True)
        self.tmp, self.conf, self.fake, self.L, self.S = _scene(
            conf_extra="auto_upgrade=yes\nauto_upgrade_margin=10\n",
            packs=[("show-a", "Show.S01E02.tr.srt"),
                   ("show-b", "Show.S01E02.1080p.WEB-DL.tr.srt")])
        menu = _menu(self.fake, self.S)
        weak = _find(menu["items"], lambda it: str(it.get("title", "")) == "Show.S01E02.tr.srt")
        self.assertIsNotNone(weak, "zayıf aday menüde yok")
        self.fake.messages["uosc-cb"](json.dumps({"type": "activate", "value": weak["value"]}))
        self.fake.run()
        self.assertIn("yüklendi", " ".join(self.fake.osd_log))

        # mpv tarafında altyazı yüklü görünsün (has_tr_sub için)
        sub_path = os.path.join(self._video_dir(), "Show.S01E02.1080p.WEB-DL.tr.srt")
        self.fake.props["track-list"] = [
            {"type": "video"},
            {"type": "sub", "lang": "tr", "external": True, "selected": True, "id": 2,
             "external-filename": sub_path},
        ]
        self.fake.osd_log.clear()
        # Menü açıkken sadece menü açılır; yeni arama için "Yeniden ara" eylemi.
        self.fake.messages["uosc-cb"](json.dumps({"type": "activate", "value": "research", "action": "run"}))
        self.fake.run()
        text = " ".join(self.fake.osd_log)
        self.assertIn("Daha iyi altyazı bulundu", text,
                      "otomatik yükseltme tetiklenmedi: %s" % self.fake.osd_log)
        self.assertIn("yüklendi", text, "yükseltme indirmesi tamamlanmadı")
        self.assertTrue(os.path.exists(sub_path), "yükseltilen altyazı diskte yok")

    def test_auto_sync_below_threshold_does_not_crash(self):
        self.tmp, self.conf, self.fake, self.L, self.S = _scene(
            conf_extra="auto_sync_below=60\n")
        menu = _menu(self.fake, self.S)
        cache = _find(menu["items"], lambda it: str(it.get("title", "")).startswith("Yerel paket önbelleği"))
        self.fake.messages["uosc-cb"](json.dumps({"type": "activate", "value": cache["items"][0]["value"]}))
        self.fake.run()
        text = " ".join(self.fake.osd_log)
        self.assertIn("otomatik eşitleniyor", text,
                      "eşik altı puan otomatik eşitlemeyi tetiklemedi: %s" % self.fake.osd_log)


if __name__ == "__main__":
    unittest.main()
