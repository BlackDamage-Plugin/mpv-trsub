#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Yeni menülerin (eşitleme durumu, ayarlar ve araçlar, sistem kontrolü,
uyum bilgisi) GERÇEKTEN çalıştığını doğrular.

Kapsam:
  - Ana menüye eşitleme durumu + ayarlar girişi eklendi (ekran kalabalığı değil)
  - En iyi eşleşme satırında uyum bilgisi ve "senkron garantisi değildir" uyarısı
  - Ayarlar YALNIZCA altyazı kolaylıklarını tutar (görüntü görünümü / çift altyazı /
    sonraki bölüm / sistem kontrolü); altyazı dışı olanlar mpv tarafında
  - Taşınanlar input.conf + mpv.conf + trsub-mpv script-message ile çalışır
  - Eylemler Lua hatası vermeden yanıt veriyor (OSD veya mpv komutu)
  - Eski menü öğeleri (verify/research/manual/ayarlar) hâlâ yerinde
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


def _make_scene(with_uosc=True):
    tmp = tempfile.mkdtemp(prefix="trsub_settings_")
    conf = os.path.join(tmp, "mpv.net")
    os.makedirs(os.path.join(conf, "script-opts"))
    if with_uosc:
        os.makedirs(os.path.join(conf, "scripts", "uosc"))
    vd = os.path.join(tmp, "dizi")
    os.makedirs(vd)
    video = os.path.join(vd, "Show.S01E02.1080p.mkv")
    with open(video, "wb") as f:
        f.write(b"\0" * 400)
    with open(os.path.join(vd, "Show.S01E03.1080p.mkv"), "wb") as f:
        f.write(b"\0" * 400)
    # yerel paket önbelleği: "en iyi eşleşme" + uyum bilgisi için gerçek sonuç
    packdir = os.path.join(conf, "trsub_cache", "packs", "cache_demo")
    os.makedirs(packdir, exist_ok=True)
    with open(os.path.join(packdir, "Show.S01E02.tr.srt"), "w", encoding="utf-8") as f:
        f.write("1\n00:00:10,000 --> 00:00:12,000\nMerhaba\n")
    with open(os.path.join(packdir, "meta.json"), "w", encoding="utf-8") as f:
        json.dump({"title": "Show", "season": 1, "provider": "cache", "provider_label": "Yerel paket önbelleği"}, f)
    sub = os.path.join(vd, "Show.S01E02.tr.srt")
    with open(sub, "w", encoding="utf-8") as f:
        f.write("1\n00:00:10,000 --> 00:00:12,000\nMerhaba\n")
    with open(os.path.join(conf, "script-opts", "trsub.conf"), "w", encoding="utf-8") as f:
        f.write("providers=cache\nauto_search=yes\nskip_if_tr_exists=no\n")
    props = {
        "path": video, "filename": os.path.basename(video), "media-title": "Show S01E02",
        "container-fps": 23.976, "duration": 1400.0, "working-directory": tmp, "platform": "linux",
        "osd-width": 1568, "osd-height": 882, "time-pos": 100.0, "sub-delay": 0.0,
        "sub-font-size": 55, "sub-border-size": 3, "sub-pos": 95, "sub-color": "#FFFFFF",
        "sub-ass-override": "no", "sub-visibility": True,
        "track-list": [
            {"type": "video"}, {"type": "audio", "lang": "eng", "selected": True},
            {"type": "sub", "lang": "tr", "external": True, "external-filename": sub,
             "selected": True, "id": 2, "codec": "subrip"},
        ],
    }
    fake = H.FakeMpv(conf, props)
    L = H.build_runtime(fake)
    with open(os.path.join(H.MPV_SCRIPT_DIR, "trsub", "main.lua"), encoding="utf-8") as fh:
        L.execute(fh.read())
    for fn in fake.events.get("file-loaded", []):
        fn()
    fake.run()
    return tmp, fake, L


@unittest.skipUnless(_LUPA_OK, "lupa yok")
class SettingsPanelTest(unittest.TestCase):
    def setUp(self):
        self.tmp, self.fake, self.L = _make_scene()

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def _menu(self):
        self.fake.commands.clear()
        self.fake.messages["trsub-menu"]()
        self.fake.run()
        opened = [c for c in self.fake.commands if c[:2] == ["script-message-to", "uosc"] and c[2] == "open-menu"]
        self.assertTrue(opened, "menü açılmadı")
        return json.loads(opened[-1][3])

    def _activate(self, value, action=None):
        payload = {"type": "activate", "value": value}
        if action:
            payload["action"] = action
        self.fake.osd_log.clear()
        self.fake.commands.clear()
        self.fake.messages["uosc-cb"](json.dumps(payload))
        self.fake.run()
        return list(self.fake.osd_log), list(self.fake.commands)

    def test_main_menu_has_status_and_settings_groups(self):
        menu = self._menu()
        titles = [i.get("title") for i in menu["items"]]
        self.assertIn("Eşitleme durumu", titles)
        self.assertIn("Ayarlar ve araçlar", titles)
        self.assertIn("Diğer işlemler", titles)
        self.assertIn("Ağ / API ayarları", titles)
        # eski kısayol satırları bozulmadı
        self.assertIn("Film / dizi ara…", titles)

    def test_settings_groups_have_nested_items(self):
        menu = self._menu()
        settings = next(i for i in menu["items"] if i.get("title") == "Ayarlar ve araçlar")
        groups = [g.get("title") for g in settings["items"]]
        # her grup kendi alt menüsünü taşımalı (ana ekranı kalabalıklaştırmadan)
        for g in settings["items"]:
            self.assertTrue(g.get("items"), "grup alt menüsüz: %r" % g.get("title"))
        # Menü YALNIZCA altyazı ile ilgili kolaylıkları tutar (kullanıcı isteği).
        self.assertTrue(any("Altyazı görünümü" in g for g in groups))
        self.assertTrue(any("sonraki bölüm" in g.lower() for g in groups))
        self.assertTrue(any("Sistem kontrolü" in g for g in groups))
        # Altyazı dışı olanlar mpv tarafına (input.conf / mpv.conf) taşındı.
        for moved in ("Görüntü profili", "Gece sesi", "Sahne işaretleri", "İntro", "geçmişi"):
            self.assertFalse(any(moved in g for g in groups),
                             "%r hâlâ altyazı menüsünde; mpv ayarlarına taşınmalıydı" % moved)

    def test_best_match_shows_fit_and_disclaimer(self):
        menu = self._menu()
        best = next((i for i in menu["items"] if i.get("value") == "best"), None)
        if best is None:
            self.skipTest("bu senaryoda sonuç yok")
        self.assertIn("senkron garantisi değildir", best.get("actions", [{}])[0].get("label", ""))

    def test_api_key_prompt_explains_where_to_get_subsource_key(self):
        """SubSource anahtarı sitede gizli bir yerde; prompt yolu adım adım göstermeli."""
        self.fake.commands.clear()
        self.L.eval("_G.trsub_config_subsource()")
        self.fake.run()
        opened = [c for c in self.fake.commands
                  if c[:2] == ["script-message-to", "uosc"] and c[2] == "open-menu"]
        self.assertTrue(opened, "anahtar menüsü açılmadı")
        menu = json.loads(opened[-1][3])
        blob = (menu.get("footnote") or "") + " " + " ".join(str(i.get("title")) for i in menu["items"])
        self.assertIn("Dashboard", blob)
        self.assertIn("Profile", blob)
        self.assertIn("EN ALT", blob.upper())
        self.assertIn("giriş yapmadan", blob.lower())
        # profil sayfasına giden tek tık eylemi
        help_rows = [i for i in menu["items"] if i.get("value") == "setting-open-help"]
        self.assertTrue(help_rows, "profil sayfasını açan satır yok")
        # eylem gerçekten tarayıcı açma komutu üretmeli
        self.fake.commands.clear()
        self.fake.subprocess_log.clear()
        self.fake.osd_log.clear()
        self.fake.messages["uosc-setting-cb"](json.dumps({"type": "activate", "value": "setting-open-help"}))
        self.fake.run()
        opened_urls = " ".join(" ".join(a) for a in self.fake.subprocess_log)
        self.assertIn("subsource.net/dashboard/profile", opened_urls,
                      "profil sayfası tarayıcıda açılmadı: %r" % opened_urls)
        self.assertTrue(any("Tarayıcıda açılıyor" in o for o in self.fake.osd_log))

    def test_system_check_action_reports_osd(self):
        osd, cmds = self._activate("sys_run")
        self.assertTrue(any("kontrol" in o.lower() for o in osd), osd)

    def test_view_profiles_apply_without_errors(self):
        for value in ("orijinal", "sığdır", "doldur"):
            osd, cmds = self._activate(value)
            self.assertTrue(osd or cmds, "%s profil eylemi sessiz kaldı" % value)
        osd, cmds = self._activate("profile_autocrop")
        self.assertTrue(osd or cmds)

    def test_subtitle_appearance_actions_change_properties(self):
        self._activate("sub_font_plus", "plus")
        before = self.fake.props.get("sub-font-size")
        self._activate("sub_font_plus", "plus")
        self.assertNotEqual(self.fake.props.get("sub-font-size"), before, "boyut değişmedi")
        self._activate("sub_color_cycle")
        self.assertNotEqual(str(self.fake.props.get("sub-color")).upper(), "#FFFFFF")
        self._activate("sub_pos_up", "up")
        self.assertNotEqual(float(self.fake.props.get("sub-pos")), 95.0)

    def test_night_audio_and_reset(self):
        osd, cmds = self._activate("night_mid")
        self.assertTrue(any("gece" in o.lower() for o in osd), osd)
        osd, cmds = self._activate("night_off")
        self.assertTrue(any("orijinal sese" in o.lower() for o in osd), osd)

    def test_bookmark_add_and_jump(self):
        osd, cmds = self._activate("bm_add")
        self.assertTrue(any("işaret" in o.lower() for o in osd), osd)
        extras = os.path.join(self.fake.conf_home, "trsub_extras.json")
        self.assertTrue(os.path.isfile(extras), "sahne işareti diske yazılmadı")
        data = json.load(open(extras, encoding="utf-8"))
        self.assertTrue(any(len(v) > 0 for v in data.get("bookmarks", {}).values()))

    def test_intro_range_and_skip(self):
        osd, _ = self._activate("intro_start")
        self.assertFalse(osd is None)
        self.fake.props["time-pos"] = 320.0
        self._activate("intro_end")
        # bölüm başındaymış gibi: intro henüz geçmemiş olmalı
        self.fake.props["time-pos"] = 150.0
        osd, cmds = self._activate("intro_skip")
        self.assertTrue(any("İntro atlandı" in o for o in osd), osd)
        self.assertTrue(any(c[0] == "seek" for c in cmds), cmds)

    def test_next_episode_detected_and_requested(self):
        # find next episode backend çağrısı dosya yüklenince tetiklenir
        self._activate("next_rescan")
        self.fake.run()
        self._activate("next_auto_toggle")
        self.activate_next_now = self._activate("next_now")
        osd, cmds = self.activate_next_now
        self.assertTrue(any(c[0] == "loadfile" for c in cmds) or any("bulunamadı" in o for o in osd),
                        "sonraki bölüm ne açıldı ne de anlaşılır hata verdi")

    def test_redownload_protects_existing_file(self):
        """Aynı altyazıyı ikinci kez indirmek dosyayı çoğaltmamalı ve nedenini söylemeli."""
        vdir = os.path.join(self.tmp, "dizi")
        self.fake.messages["trsub-search"]("Show S01E02")
        self.fake.run()
        self.fake.messages["trsub-menu"]()
        self.fake.run()
        self.fake.messages["uosc-cb"](json.dumps({"type": "activate", "value": "best"}))
        self.fake.run()
        first = [o for o in self.fake.osd_log if "yüklendi" in o]
        self.assertTrue(first, "ilk indirme bildirimi yok")
        after_first = sorted(f for f in os.listdir(vdir) if f.endswith(".srt"))
        self.assertTrue(after_first)

        self.fake.messages["trsub-menu"]()
        self.fake.run()
        self.fake.messages["uosc-cb"](json.dumps({"type": "activate", "value": "best"}))
        self.fake.run()
        after_second = sorted(f for f in os.listdir(vdir) if f.endswith(".srt"))
        self.assertEqual(after_first, after_second, "ikinci indirme yeni kopya oluşturdu")
        second = [o for o in self.fake.osd_log if "yüklendi" in o][-1]
        self.assertIn("zaten vardı", second)
        self.assertIn("yeni kopya oluşturulmadı", second)

    def test_favorite_toggle_persists(self):
        osd, _ = self._activate("fav_toggle")
        self.assertTrue(any("avori" in o for o in osd), osd)

    def test_dual_subtitles_share_screen(self):
        # ikinci altyazı izi eklenmiş bir sahne: TR (seçili) + EN
        tracks = list(self.fake.props.get("track-list") or [])
        tracks.append({"type": "sub", "lang": "en", "external": True,
                       "external-filename": "/tmp/Show.S01E02.en.srt", "selected": False,
                       "id": 3, "codec": "subrip"})
        self.fake.props["track-list"] = tracks
        osd, _ = self._activate("dual_toggle")
        self.assertTrue(any("İki altyazı" in o for o in osd), osd)
        self.assertEqual(str(self.fake.props.get("secondary-sid")), "3")
        self.assertTrue(self.fake.props.get("secondary-sub-visibility"))
        # kapat
        osd, _ = self._activate("dual_toggle")
        self.assertTrue(any("kapatıldı" in o for o in osd), osd)
        self.assertEqual(str(self.fake.props.get("secondary-sid")), "no")

    def test_dual_subtitle_cycle_switches_track(self):
        tracks = list(self.fake.props.get("track-list") or [])
        for lang, tid in (("en", 3), ("de", 4)):
            tracks.append({"type": "sub", "lang": lang, "external": True,
                           "external-filename": "/tmp/Show.S01E02.%s.srt" % lang,
                           "selected": False, "id": tid, "codec": "subrip"})
        self.fake.props["track-list"] = tracks
        self._activate("dual_toggle")
        first = str(self.fake.props.get("secondary-sid"))
        self._activate("dual_cycle")
        second = str(self.fake.props.get("secondary-sid"))
        self.assertNotEqual(first, second, "İkinci altyazı izi değişmedi")
        self.assertIn(second, ("3", "4"))

    def test_dual_subtitle_positions_swapped(self):
        self.fake.props["secondary-sub-pos"] = 8
        osd, _ = self._activate("dual_swap")
        self.assertAlmostEqual(float(self.fake.props.get("sub-pos")), 8.0, places=1)
        self.assertAlmostEqual(float(self.fake.props.get("secondary-sub-pos")), 95.0, places=1)

    def test_intro_from_chapter_markers(self):
        self.fake.props["chapter-list"] = [
            {"title": "Opening", "time": 30.0},
            {"title": "Part 1", "time": 120.0},
            {"title": "Ending", "time": 1300.0},
        ]
        osd, _ = self._activate("intro_from_chapters")
        self.assertTrue(any("intro" in o.lower() for o in osd), osd)

    def test_resume_position_offered_from_history(self):
        # ilk oturumda konum kaydet
        self.fake.props["time-pos"] = 600.0
        for fn in self.fake.events.get("end-file", []):
            fn()
        self.fake.run()
        osd, cmds = self._activate("resume_pos")
        self.assertTrue(any("Kaldığın yerden" in o for o in osd), osd)
        self.assertTrue(any(c[0] == "seek" and c[1].startswith("600") for c in cmds), cmds)

    def test_legacy_ass_menu_panels_are_reachable(self):
        """uosc yokken (ASS yedek menü) Tab / Shift+Tab / Esc ile paneller açılmalı.

        Hata sınıfı: bind_menu_keys() switch_pane'i tanımından önce çağırırsa
        yalnız gerçek oynatmada patlar; bu test o bağı kilitler.
        """
        tmp, fake, L = _make_scene(with_uosc=False)
        try:
            fake.messages["trsub-menu"]()
            fake.run()
            self.assertTrue(fake.forced.get("trsub-m-tab"), "Tab tuşu bağlanmadı")
            self.assertTrue(fake.forced.get("trsub-m-stab"), "Shift+Tab tuşu bağlanmadı")

            fake.forced["trsub-m-tab"][1]()
            fake.run()
            text = fake.overlay_data[-1] or ""
            self.assertIn("Seçili altyazı", text, "Tab eşitleme panelini açmadı")

            fake.forced["trsub-m-stab"][1]()
            fake.run()
            text = fake.overlay_data[-1] or ""
            self.assertIn("Altyazı görünümü", text, "Shift+Tab ayarlar panelini açmadı")

            fake.forced["trsub-m-esc"][1]()
            fake.run()
            text = fake.overlay_data[-1] or ""
            self.assertNotIn("Görüntü profili", text, "Esc ana menüye dönmedi")
            self.assertIn("Eşitleme durumu", text, "Esc sonrası ana menü kısayolları yok")
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

    def test_sync_panel_shows_elapsed_time_while_syncing(self):
        """Eşitleme sürerken panel aşamayı, seçili ses izini ve geçen süreyi göstermeli."""
        # eşitlemeyi başlat (motor yok → hata döner ama önce "sürüyor" durumu kurulur)
        self.fake.messages["trsub-sync"]()
        # geri çağrı kuyruğu çalışmadan paneli aç → S.syncing == true
        self.fake.messages["trsub-menu"]()
        self.fake.run()
        opened = [c for c in self.fake.commands if c[:2] == ["script-message-to", "uosc"]]
        self.assertTrue(opened)
        menu = json.loads(opened[-1][3])
        panel = next(i for i in menu["items"] if i.get("title") == "Eşitleme durumu")
        rows = panel.get("items") or []
        titles = " ".join(str(r.get("title")) for r in rows)
        self.assertIn("Ses izi", titles)
        self.assertIn("Gecikme", titles)
        # eşitleme geri çağrısı henüz işlenmediği için "sürüyor" satırı görünmeli
        sync_rows = [r for r in rows if "Eşitleme sürüyor" in str(r.get("title"))]
        self.assertTrue(sync_rows, "eşitleme sürerken durum satırı yok: %r" % titles)
        hint = str(sync_rows[0].get("hint"))
        self.assertIn("geçen süre", hint)
        self.assertIn("aşama", hint)

    def test_status_panel_rows(self):
        self.fake.messages["trsub-status"]()
        self.fake.run()
        opened = [c for c in self.fake.commands if c[:2] == ["script-message-to", "uosc"]]
        self.assertTrue(opened)
        menu = json.loads(opened[-1][3])
        titles = [i.get("title") for i in menu["items"]]
        self.assertTrue(any("Seçili altyazı" in t for t in titles), titles)
        self.assertTrue(any("Gecikme" in t for t in titles), titles)
        self.assertTrue(any("sonuç" in t.lower() or "Sonuç" in t for t in titles), titles)


if __name__ == "__main__":
    unittest.main(verbosity=2)

    # ------------------------------------------------------------------ mpv'e taşınanlar
    def test_moved_extras_still_work_via_script_message(self):
        """Menüden çıkarılanlar hâlâ çalışmalı: input.conf → trsub-mpv <eylem>."""
        tmp, fake, L = _make_scene()
        try:
            # gece sesi: aç (orta) → af filtresi eklenir, kapat → kaldırılır
            fake.messages["trsub-mpv"]("night_mid")
            fake.run()
            added = [c for c in fake.commands if c[:3] == ["no-osd", "af", "add"]]
            self.assertTrue(added, "night_mid ses filtresi eklemedi")
            self.assertIn("trsub_night", " ".join(added[-1]))
            fake.messages["trsub-mpv"]("night_off")
            fake.run()
            removed = [c for c in fake.commands if c[:3] == ["no-osd", "af", "remove"]]
            self.assertTrue(removed, "night_off filtreyi kaldırmadı")

            # sahne işareti: extras dosyasına yazılmalı
            fake.messages["trsub-mpv"]("bookmark_add")
            fake.run()
            extras_path = os.path.join(tmp, "mpv.net", "trsub_extras.json")
            self.assertTrue(os.path.isfile(extras_path), "bookmark_add extras dosyası yazmadı")
            with open(extras_path, encoding="utf-8") as f:
                data = json.load(f)
            self.assertTrue(data.get("bookmarks"), "extras içinde bookmarks bölümü yok")

            # görüntü profili: crop_stretch script-binding'ine delege etmeli
            before = len(fake.commands)
            fake.messages["trsub-mpv"]("image_fill")
            fake.run()
            new_cmds = fake.commands[before:]
            self.assertTrue(any("crop_stretch/toggle_crop" in " ".join(c) for c in new_cmds),
                            "image_fill crop_stretch'e delege etmedi: %s" % (new_cmds,))

            # bilinmeyen eylem sessiz kalmamalı
            fake.osd_log.clear()
            fake.messages["trsub-mpv"]("yok_boyle_sey")
            fake.run()
            self.assertTrue(any("Bilinmeyen" in m for m in fake.osd_log),
                            "bilinmeyen eylem sessizce yutuldu")
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

    def test_input_conf_carries_moved_features(self):
        """Taşınanlar gerçekten input.conf/mpv.conf'ta olmalı (regresyon kilidi)."""
        root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        with open(os.path.join(root, "input.conf"), encoding="utf-8-sig") as f:
            inp = f.read()
        for action in ("image_menu", "night_toggle", "bookmark_add", "intro_skip", "history"):
            self.assertIn("trsub-mpv " + action, inp,
                          "input.conf'ta trsub-mpv %s yok (menüden çıkarıldı, burada olmalı)" % action)
        with open(os.path.join(root, "mpv.conf"), encoding="utf-8") as f:
            conf = f.read()
        self.assertIn("resume-playback=yes", conf,
                      "mpv.conf'ta resume-playback yok (kaldığın yerden devam taşınmadı)")
