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


def _make_scene(with_uosc=True, extra_scripts=()):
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
    if extra_scripts:
        # crop_stretch gibi yardimci scriptler ayni Lua ortamina yuklenir ve
        # script-message-to mesajlari gercekte oldugu gibi iletilir.
        fake.route_messages = True
        for name in extra_scripts:
            path = os.path.join(H.MPV_SCRIPT_DIR, name)
            with open(path, encoding="utf-8") as fh:
                L.execute(fh.read())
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


if __name__ == "__main__":
    unittest.main(verbosity=2)


@unittest.skipUnless(_LUPA_OK, "lupa yok (CI: sonraki adimda kuruluyor)")
class ToolsRowsTest(unittest.TestCase):
    """'Diğer işlemler' altındaki yeni araç satırları gerçekten çalışıyor mu?

    Her satır tıklanır ve ETKİSİ doğrulanır (mpv özelliği değişti mi, OSD
    çıktı mı, komut gitti mi). Ölü buton / donma yasak.
    """

    def setUp(self):
        # crop_stretch.lua gercek kurulumda da kurulu; goruntu profilleri orada
        self.tmp, self.fake, self.L = _make_scene(extra_scripts=("crop_stretch.lua",))

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def _menu(self):
        self.fake.messages["trsub-menu"]()
        self.fake.run()
        payloads = [c for c in self.fake.commands if c[:2] == ["script-message-to", "uosc"]
                    and c[2] == "open-menu"]
        self.assertTrue(payloads, "menü açılmadı")
        return json.loads(payloads[-1][3])

    def _rows(self):
        menu = self._menu()
        quick = next(i for i in menu["items"] if i.get("title") == "Diğer işlemler")
        return {i.get("value"): i for i in quick.get("items", [])}

    def _click(self, value, action="run"):
        self.fake.messages["uosc-cb"](json.dumps({"type": "activate", "value": value, "action": action}))
        self.fake.run()

    # -- #5 görüntü profilleri -------------------------------------------
    def test_view_profile_fill_applies_zoom(self):
        rows = self._rows()
        self.assertIn("viewprofiles", rows)
        self._click("view_fill")
        self.assertEqual(self.fake.props.get("video-zoom"), 0.34,
                         "Doldur profili video-zoom uygulamadı")
        self.assertEqual(self.fake.props.get("panscan"), 1.0)
        self.assertTrue(any("Doldur" in m for m in self.fake.osd_log), "kullanıcıya geri bildirim yok")

    def test_view_profile_original_resets(self):
        self._click("view_stretch")
        self._click("view_original")
        self.assertEqual(self.fake.props.get("video-zoom"), 0.0)
        self.assertEqual(self.fake.props.get("panscan"), 0.0)
        self.assertEqual(self.fake.props.get("keepaspect"), "yes")

    # -- #6 altyazı görünümü ---------------------------------------------
    def test_sub_size_up_down(self):
        rows = self._rows()
        self.assertIn("subappearance", rows)
        before = self.fake.props.get("sub-font-size") or 42
        self._click("sub_size", "inc")
        after = self.fake.props["sub-font-size"]
        self.assertGreater(after, before, "yazı boyutu büyümedi")
        self._click("sub_size", "dec")
        self.assertEqual(self.fake.props["sub-font-size"], before, "küçültme geri dönmedi")

    def test_sub_color_yellow(self):
        self._click("sub_color_yellow")
        self.assertIn("FFFF00", str(self.fake.props.get("sub-color", "")),
                      "sarı renk uygulanmadı")

    def test_sub_ass_style_kept(self):
        self._click("sub_ass_keep")
        self.assertEqual(self.fake.props.get("sub-ass-override"), "no",
                         "ASS stilleri korunmadı")

    # -- #7 gece sesi ----------------------------------------------------
    def test_night_sound_toggles_af(self):
        rows = self._rows()
        self.assertIn("nightsound", rows)
        self._click("night_toggle")
        self.assertIn("acompressor", str(self.fake.props.get("af", "")), "ses filtresi uygulanmadı")
        self._click("night_off")
        self.assertEqual(self.fake.props.get("af"), "", "orijinal sese dönülmedi")

    # -- #9 iki altyazı --------------------------------------------------
    def test_dual_subtitle_selects_secondary(self):
        rows = self._rows()
        self.assertIn("dualsub", rows)
        kids = rows["dualsub"]["items"]
        pick = [k for k in kids if str(k.get("value", "")).startswith("dual_pick_")]
        self.assertTrue(pick, "altyazı izleri listelenmedi")
        self._click(pick[0]["value"])
        self.assertIsNotNone(self.fake.props.get("secondary-sid"),
                             "ikincil altyazı ayarlanmadı")
        self._click("dual_off")
        self.assertEqual(self.fake.props.get("secondary-sid"), 0)

    # -- #11 intro atlama ------------------------------------------------
    def test_intro_row_sends_sponsorblock_message(self):
        rows = self._rows()
        self.assertIn("intro", rows)
        self.fake.commands.clear()
        self._click("intro_skip_now")
        sent = [c for c in self.fake.commands
                if c[:3] == ["script-message-to", "sponsorblock", "sb-skip-next"]]
        self.assertTrue(sent, "SponsorBlock köprüsüne mesaj gitmedi; komutlar: %s" % (self.fake.commands,))

    # -- #12 geçmiş/favoriler -------------------------------------------
    def test_history_row_present_and_favorite_click_works(self):
        rows = self._rows()
        self.assertIn("history", rows)
        kids = rows["history"]["items"]
        fav = [k for k in kids if k.get("value") in ("fav_add", "fav_remove")]
        self.assertTrue(fav, "favori eylemi yok")
        self.fake.commands.clear()
        self._click(fav[0]["value"])
        # backend çağrısı (subprocess) gitmeli; hata olsa da kullanıcıya OSD dönmeli
        self.assertTrue(self.fake.commands or self.fake.osd_log,
                        "favori tıklaması hiçbir etki üretmedi")

    # -- #8 sonraki bölüm ------------------------------------------------
    def test_next_episode_row_responds(self):
        rows = self._rows()
        self.assertIn("nextepisode", rows)
        self._click("nextepisode")
        self.assertTrue(any("Sonraki bölüm" in m or "bölüm" in m for m in self.fake.osd_log),
                        "sonraki bölüm tıklaması sessiz kaldı (ölü buton)")

    def test_auto_next_toggle_writes_option(self):
        self._click("auto_next_toggle")
        self.assertTrue(any("Otomatik sonraki bölüm" in m for m in self.fake.osd_log),
                        "otomatik geçiş anahtarı cevap vermedi")


@unittest.skipUnless(_LUPA_OK, "lupa yok (CI: sonraki adimda kuruluyor)")
class SyncStatusPanelTest(unittest.TestCase):
    """#2: Eşitleme 'kara kutu' olmamalı.

    Gerçek backend alt süreç olarak koşar; panel sonucu (motor, süre, hata,
    kaydırma) göstermeli. Bu ortamda LAPSE/alass yok → dürüst bir hata satırı
    çıkmalı, donma veya sessiz kalma OLMAMALI.
    """

    def setUp(self):
        self.tmp, self.fake, self.L = _make_scene()

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def _capture_menu(self):
        """Menüyü AÇIK duruma getir ve uosc'ye giden içeriği yakala."""
        self._payload = None
        # toggle olduğu için en fazla 3 denemede açık duruma gelinir
        for _ in range(3):
            self.fake.commands.clear()
            self.fake.messages["trsub-menu"]()
            self.fake.run()
            payloads = [c for c in self.fake.commands
                        if c[:2] == ["script-message-to", "uosc"] and c[2] == "open-menu"]
            if payloads:
                self._payload = json.loads(payloads[-1][3])
                self._opened = True
                return
        self.fail("menü açılamadı (toggle kilitlendi)")

    def _quick_rows(self):
        self._capture_menu()
        quick = next(i for i in self._payload["items"] if i.get("title") == "Diğer işlemler")
        return {i.get("value"): i for i in quick.get("items", [])}

    def test_panel_shows_engine_duration_and_result(self):
        rows = self._quick_rows()
        self.assertIn("syncstatus", rows)
        row = rows["syncstatus"]
        self.assertTrue(row.get("items"), "eşitleme durumu alt satır üretmiyor")

        # paneli aç -> backend gerçekten koşar (menü açıkken, tazeleme yolu çalışsın)
        self.fake.messages["trsub-menu"]()
        self._opened = True
        self.fake.commands.clear()
        self.fake.messages["uosc-cb"](json.dumps(
            {"type": "activate", "value": "syncstatus", "action": "run"}))
        self.fake.run()

        # backend çağrısı gitmiş olmalı (gerçek alt süreç)
        self.assertTrue(self.fake.subprocess_log, "eşitleme backend'i hiç çağrılmadı")

        # sonuç panelde: tazelenen menüde 'Motor' ya da 'Aşama' satırı
        rows2 = self._quick_rows()
        kids = rows2["syncstatus"].get("items") or []
        titles = " | ".join(str(k.get("title", "")) for k in kids)
        hints = " | ".join(str(k.get("hint", "")) for k in kids)
        self.assertTrue(("Motor" in titles) or ("Aşama" in titles),
                        "panelde motor/aşama bilgisi yok: %s" % titles)
        self.assertTrue(hints.strip(" |") != "", "panelde hiçbir değer görünmüyor")

    def test_panel_never_freezes_on_failure(self):
        self.fake.messages["trsub-menu"]()
        self._opened = True
        self.fake.messages["uosc-cb"](json.dumps(
            {"type": "activate", "value": "syncstatus", "action": "run"}))
        self.fake.run()
        self.assertTrue(self.fake.osd_log, "eşitleme başarısızken kullanıcıya hiç mesaj gitmedi")
        # menü hâlâ açılıp çizilebiliyor olmalı (kilitlenme yok)
        rows = self._quick_rows()
        self.assertIn("syncstatus", rows)
