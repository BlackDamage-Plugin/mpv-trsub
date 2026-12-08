#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""uosc menusundeki HER satir ve HER ikon GERCEKTEN cevap vermeli.

Neden bu test var (kullanici raporu, 2026-12-08):
  "Sıradaki sonucu dene" ve "Film / dizi ara…" satirlari tiklayinca hicbir sey
  yapmiyordu. Sebep Lua 5.1 kapsam (scope) hatasiydi:

      mp.register_script_message("uosc-cb", function() ... download_item(it) ... end)
      ...
      local function download_item(it, auto)   -- <<< TANIM COK SONRA

  `local function`, tanimlandigi satirdan ONCE gorunmez. Bu yuzden menuden
  cagrildiginda `download_item` global olarak aranip `nil` bulunuyordu:
  "attempt to call global 'download_item' (a nil value)". Hata mesaj kuyrugunda
  kayboldugu icin kullaniciya sadece "buton calismiyor" olarak yansiyordu.

  Ayni hata sinifi: `select_local_sub` ve `delete_subtitle_file` de menuden
  cagriliyordu (yerel altyazi satirina tiklayinca Lua hatasi).

  Ikinci hata: `S.tried` hic sifirlanmiyordu. Ilk "Sıradaki sonucu dene"
  denemesinden sonra buton kalici olarak "Denenecek baska sonuc kalmadi"
  diyordu - yani olu buton.

  Ucuncu hata: arama paletinden sonra `open_menu()` "update-menu" gonderiyordu;
  uosc bunu yalnizca AYNI tipte menu acikken uygular, aksi halde sessizce yok
  sayar -> "Film / dizi ara" akisindan sonra buton cevap vermiyor gibi gorunur.

Bu dosya bu uc hatayi da kalici olarak kilitler: menudeki tum satirlar ve tum
actions cagrilir, hicbiri Lua hatasi vermemeli ve her biri kullaniciya gorunur
bir tepki (OSD, komut veya menu) uretmeli.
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
except Exception as _exc:  # pragma: no cover
    H = None
    _LUPA_OK = False
    _LUPA_ERR = str(_exc)

MAIN_LUA = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                        "scripts", "trsub", "main.lua")


def _scene(providers="cache,subdl", with_sub=True):
    tmp = tempfile.mkdtemp(prefix="menudead_")
    conf = os.path.join(tmp, "mpv.net")
    os.makedirs(os.path.join(conf, "script-opts"))
    os.makedirs(os.path.join(conf, "scripts", "uosc"))   # uosc kurulu
    vd = os.path.join(tmp, "film")
    os.makedirs(vd)
    video = os.path.join(vd, "Inception.2010.mkv")
    with open(video, "wb") as f:
        f.write(b"\0" * 500)
    tracks = [{"type": "video"}, {"type": "audio", "lang": "eng"}]
    if with_sub:
        sub = os.path.join(vd, "Inception.2010.tr.srt")
        with open(sub, "w", encoding="utf-8") as f:
            f.write("1\n00:00:10,000 --> 00:00:12,000\nMerhaba\n")
        tracks.append({"type": "sub", "lang": "tr", "external": True,
                       "external-filename": sub, "selected": True, "id": 2})
    with open(os.path.join(conf, "script-opts", "trsub.conf"), "w", encoding="utf-8") as f:
        f.write("providers=%s\nauto_search=no\n" % providers)
    props = {
        "path": video, "filename": os.path.basename(video), "media-title": "Inception (2010)",
        "container-fps": 24.0, "duration": 8000.0, "working-directory": tmp, "platform": "linux",
        "osd-width": 1568, "osd-height": 882, "mouse-pos": {"x": 800, "y": 700},
        "vid": 1, "aid": 2, "sid": 3, "track-list": tracks,
    }
    fake = H.FakeMpv(conf, props)
    L = H.build_runtime(fake)
    # eksik mp fonksiyonlari gercek mpv'de var; sahte ortamda da olmali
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


def _item(i, score, rel):
    return {"provider": "cache", "id": "p%d" % i, "release": rel, "title": rel,
            "score": score, "url": "file:///does-not-exist-%d.srt" % i,
            "page": "http://example.invalid/page%d" % i, "releases": {}}


def _open_menu_with_results(fake, L, S, count=3, allow_update=False):
    items = L.table()
    for i in range(1, count + 1):
        items[i] = H.py_to_lua(L, _item(i, 90 - i * 10, "Inception.2010.part%d.tr.srt" % i))
    S.results = L.table()
    S.results["cache"] = L.table(status="ok", label="Yerel paket önbelleği", total=count, results=items)
    S.results["subdl"] = L.table(status="error", label="SubDL", error="API anahtarı yok", results=L.table())
    S.searched = True
    fake.commands.clear()
    if not S.menu_open:
        fake.messages["trsub-menu"]()
        fake.run()
    else:
        # menu zaten acik: icerigi tazelemek icin kapali gibi davran
        fake.messages["uosc-cb"](json.dumps({"type": "close"}))
        fake.messages["trsub-menu"]()
        fake.run()
    opened = [c for c in fake.commands if c[:3] == ["script-message-to", "uosc", "open-menu"]]
    if not opened:
        # uosc menu zaten acikken yalnizca update-menu gonderilir; icerigi oradan al
        updated = [c for c in fake.commands if c[:3] == ["script-message-to", "uosc", "update-menu"]]
        if updated:
            return json.loads(updated[-1][3])
    assert opened, "menu acilmadi"
    return json.loads(opened[-1][3])


@unittest.skipUnless(_LUPA_OK, "lupa yok (CI: sonraki adimda kuruluyor)")
class UoscMenuDeadButtonTest(unittest.TestCase):
    def setUp(self):
        self.tmp, self.fake, self.L, self.S = _scene()

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def _send(self, payload):
        """uosc-cb'yi cagirir; Lua hatasi olursa testi patlatir."""
        self.fake.messages["uosc-cb"](json.dumps(payload, ensure_ascii=False))
        self.fake.run()

    def _activate(self, index, value, action=None, keep_open=True):
        ev = {"type": "activate", "index": index, "value": value, "is_pointer": True,
              "keep_open": keep_open, "menu_id": "{root}", "alt": False, "ctrl": False, "shift": False}
        if action:
            ev["action"] = action
        # NOT: indirme asenkron bittiği için OSD tepkisi fake.run()'dan SONRA gelir;
        # bu yüzden durum değişimlerini de sayıyoruz.
        before = (len(self.fake.commands), len(self.fake.osd_log),
                  len(self.fake.props_set), len(self.fake.opened_targets))
        self._send(ev)
        after = (len(self.fake.commands), len(self.fake.osd_log),
                 len(self.fake.props_set), len(self.fake.opened_targets))
        return before != after

    # ------------------------------------------------------------------ hata 1
    def test_try_next_row_is_not_a_lua_error(self):
        """"Sıradaki sonucu dene" Lua hatasi vermemeli ve indirmeyi baslatmali.

        v1.4 birleşik kart: ayrı satır yerine "En iyi eşleşme" kartının
        `try_next` eylemi; davranış aynı (value=best, action=try_next).
        """
        menu = _open_menu_with_results(self.fake, self.L, self.S)
        best = next(it for it in menu["items"] if it.get("value") == "best")
        names = [a.get("name") for a in (best.get("actions") or [])]
        self.assertIn("try_next", names, "Sıradaki sonucu dene eylemi kartta yok: %s" % names)
        self.fake.osd_log.clear()
        reacted = self._activate(1, "best", "try_next")
        self.assertTrue(reacted, "Sıradaki sonucu dene hic tepki vermedi")
        text = " ".join(self.fake.osd_log)
        self.assertIn("İndiriliyor", text, "Sıradaki sonucu dene indirme baslatmadi: %s" % (self.fake.osd_log,))
        self.assertNotIn("Denenecek başka sonuç kalmadı", text)

    def test_try_next_works_more_than_once(self):
        """Ayni oturumda ikinci kez basilinca da cevap vermeli: sirada sonuc varsa
        bir sonrakine gecmeli, kalmadiysa bunu ACIKCA soylemeli (sessiz kalmamali)."""
        _open_menu_with_results(self.fake, self.L, self.S)
        self.fake.osd_log.clear()
        self.fake.messages["uosc-cb"](json.dumps({"type": "activate", "value": "try_next", "action": "try_next"}))
        self.fake.run()
        first = " ".join(self.fake.osd_log)
        self.fake.osd_log.clear()
        self.fake.messages["uosc-cb"](json.dumps({"type": "activate", "value": "try_next", "action": "try_next"}))
        self.fake.run()
        second = " ".join(self.fake.osd_log)
        self.assertIn("İndiriliyor", first, "ilk 'sıradaki' indirmesi baslamadi: %s" % first)
        self.assertTrue(second.strip(), "ikinci 'sıradaki' denemesi hic cevap vermedi (olu buton)")
        self.assertTrue(("İndiriliyor" in second) or ("denendi" in second) or ("Denenecek" in second),
                        "ikinci 'sıradaki' denemesi anlamsiz cevap verdi: %s" % second)

    def test_new_search_resets_tried_set(self):
        """Yeni arama denenmis listesini sifirlamali; aksi halde buton kalici olarak olur."""
        _open_menu_with_results(self.fake, self.L, self.S)
        self.fake.messages["uosc-cb"](json.dumps({"type": "activate", "value": "try_next", "action": "try_next"}))
        self.fake.run()
        self.S.tried = self.L.table()
        self.S.tried["hepsi"] = True   # simule: tum sonuclar denendi
        self.fake.osd_log.clear()
        self.fake.messages["trsub-search"]("Inception 2010")
        self.fake.run()
        keys = self.L.eval("function(t) local n = 0 for _ in pairs(t) do n = n + 1 end return n end")(self.S.tried)
        self.assertEqual(keys, 0, "yeni arama S.tried listesini sifirlamadi")

    # ------------------------------------------------------------------ hata 2
    def test_manual_search_row_opens_search(self):
        """"Film / dizi ara…" hem satir tiklamasi hem ikon eylemi ile calismali."""
        menu = _open_menu_with_results(self.fake, self.L, self.S)
        idx, row = next((i, it) for i, it in enumerate(menu["items"], 1)
                        if it.get("value") == "manual")
        self.assertEqual(row.get("title"), "Film / dizi ara…")
        for action in (None, "open_search"):
            self.fake.commands.clear()
            reacted = self._activate(idx, "manual", action)
            self.assertTrue(reacted, "Film / dizi ara… tepki vermedi (action=%s)" % action)
            opened = [c for c in self.fake.commands
                      if c[:3] == ["script-message-to", "uosc", "open-menu"]]
            self.assertTrue(opened, "arama paleti acilmadi (action=%s)" % action)
            payload = json.loads(opened[-1][3])
            self.assertEqual(payload.get("type"), "trsub-search")
            self.assertEqual(payload.get("on_search"), "callback")

    def test_search_submit_returns_to_results_with_open_menu(self):
        """Arama gonderildikten sonra sonuc listesi GERCEKTEN acilmali.

        uosc 'update-menu'yu yalnizca ayni tip menu acikken uygular; bu yuzden
        sonuc listesi her zaman 'open-menu' ile acilmali (aksi halde buton
        cevap vermiyor gibi gorunuyordu)."""
        _open_menu_with_results(self.fake, self.L, self.S)
        self.fake.commands.clear()
        self.fake.messages["uosc-search-cb"](json.dumps({"type": "search", "query": "Inception 2010"}))
        self.fake.messages["uosc-search-cb"](json.dumps({"type": "activate", "value": "manual-search-submit"}))
        self.fake.run()
        opened = [c for c in self.fake.commands
                  if c[:3] == ["script-message-to", "uosc", "open-menu"]]
        updated = [c for c in self.fake.commands
                   if c[:3] == ["script-message-to", "uosc", "update-menu"]]
        self.assertTrue(opened, "arama sonrasi menu acilmadi (update-menu yok sayilir): %s"
                        % ([c[:3] for c in self.fake.commands],))
        self.assertFalse(updated and not opened, "menu yalnizca update-menu ile gonderildi")

    def test_manual_search_cancel_returns_to_results(self):
        _open_menu_with_results(self.fake, self.L, self.S)
        self.fake.commands.clear()
        self.fake.messages["uosc-search-cb"](json.dumps({"type": "activate", "value": "manual-search-cancel"}))
        self.fake.run()
        opened = [c for c in self.fake.commands
                  if c[:3] == ["script-message-to", "uosc", "open-menu"] and len(c) > 3]
        self.assertTrue(opened, "arama iptal edilince sonuc listesi acilmadi")
        self.assertEqual(json.loads(opened[-1][3]).get("type"), "trsub-menu")

    # ------------------------------------------------------------------ hata 3
    def test_local_subtitle_row_is_not_a_lua_error(self):
        """Yerel altyazi satirina tiklamak Lua hatasi vermemeli (select_local_sub).

        v1.4 UI sadeleştirme: yerel altyazılar ana menüde değil,
        "İndirilenler (N)" alt menüsündedir; arama özyinelemeli yapılır.
        """
        menu = _open_menu_with_results(self.fake, self.L, self.S)

        def find_locals(items):
            found = []
            for it in items:
                if str(it.get("value", "")).startswith("local_"):
                    found.append(it)
                if it.get("items"):
                    found.extend(find_locals(it["items"]))
            return found

        locals_ = find_locals(menu["items"])
        self.assertTrue(locals_, "indirilen yerel altyazi satiri menude yok (İndirilenler alt menüsü)")
        self.fake.osd_log.clear()
        reacted = self._activate(1, locals_[0]["value"])
        self.assertTrue(reacted, "yerel altyazi satiri tepki vermedi")
        self.assertIn("Altyazı", " ".join(self.fake.osd_log))

    def test_every_row_reacts(self):
        """Menudeki TUM satirlar ve TUM actions en az bir gorunur tepki uretmeli.

        Her oge icin menu yeniden tohumlanir (bazi eylemler arama baslatip
        sonuc listesini degistirir; bu gercek kullanimda da boyle)."""
        menu = _open_menu_with_results(self.fake, self.L, self.S)
        entries = []

        def walk(items, path):
            for it in items:
                title = it.get("title") or "?"
                if it.get("items"):
                    walk(it["items"], path + [title])
                    continue
                if it.get("value") is None or it.get("selectable") is False:
                    continue
                entries.append((path + [title], it["value"]))
                for a in (it.get("actions") or []):
                    entries.append((path + [title] + ["-> " + (a.get("name") or "?")], it["value"],
                                    a.get("name")))
        walk(menu["items"], [])

        problems = []
        for entry in entries:
            path, value = entry[0], entry[1]
            action = entry[2] if len(entry) > 2 else None
            # temiz durum: sonuclari geri koy ve menuyu ac
            if not self.S.menu_open:
                self.fake.messages["trsub-menu"]()
                self.fake.run()
            _open_menu_with_results(self.fake, self.L, self.S)
            try:
                reacted = self._activate(1, value, action)
            except Exception as exc:            # Lua hatasi = olu buton
                problems.append("%s HATA: %s" % (" > ".join(path), str(exc).splitlines()[0]))
                continue
            if not reacted:
                problems.append("%s sessiz (tepki yok)" % (" > ".join(path),))
        self.assertFalse(problems, "olu/sessiz menü oğeleri:\n  " + "\n  ".join(problems))

@unittest.skipUnless(_LUPA_OK, "lupa yok (CI: sonraki adimda kuruluyor)")
class LuaForwardDeclarationTest(unittest.TestCase):
    """Lua 5.1 kapsam regresyonu: tanimindan once kullanilan yerel (local)
    fonksiyonlar olmamali. Bu, 'attempt to call global ... (a nil value)'
    sinifindaki olu butonlari kaynaktan yakalar."""

    def test_no_local_function_used_before_declaration(self):
        import re
        with open(MAIN_LUA, encoding="utf-8") as f:
            lines = f.read().splitlines()
        decls = {}
        forward = " ".join(lines)  # placeholder
        for i, line in enumerate(lines, 1):
            m = re.match(r"^local\s+function\s+([A-Za-z_]\w*)", line)
            if m:
                decls.setdefault(m.group(1), i)
            # toplu ileri bildirim:  local a, b, c
            m = re.match(r"^local\s+([A-Za-z_]\w*(?:\s*,\s*[A-Za-z_]\w*)+)\s*$", line)
            if m:
                for n in m.group(1).split(","):
                    decls.setdefault(n.strip(), i)
        problems = []
        for name, dline in sorted(decls.items(), key=lambda kv: kv[1]):
            pat = re.compile(r"(?<![\w.:])" + re.escape(name) + r"(?![\w])")
            call = re.compile(r"(?<![\w.:])" + re.escape(name) + r"\s*\(")
            for i, line in enumerate(lines, 1):
                if i >= dline:
                    break
                stripped = line.strip()
                if stripped.startswith("--"):
                    continue
                # sadece CAGRI onemli: `x = deger` (ayni isimli ayar anahtari) degil
                if not call.search(line):
                    continue
                if re.match(r"^\s*local\s", line) and name in line.split("=")[0]:
                    continue   # ileri bildirimin kendisi
                problems.append("%s (tanim: satir %d) satir %d'de cagrilmis" % (name, dline, i))
        self.assertFalse(problems,
                         "Lua 5.1 kapsam hatasi -> menuden cagrilinca nil olur:\n  "
                         + "\n  ".join(problems))


if __name__ == "__main__":
    unittest.main(verbosity=2)
