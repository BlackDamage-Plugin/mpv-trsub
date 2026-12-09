# mpv-trsub v1.4.1 — Altyazı menüsü düğmesi kilitlenme/açılmama düzeltmesi

## 🇹🇷 Türkçe

### Sorun ve Kesin Düzeltme
- **Altyazı menüsü düğmesinin (`文A` / `Ctrl+T`) kendi kendine bozulup açılmama sorunu giderildi:**
  - `trsub`, menünün açık olup olmadığını yalnızca kendi içindeki `S.menu_open` değişkeniyle takip ediyordu. `uosc` menüsü dışarıdan kapandığında, başka bir alt menü (`trsub-history`, `trsub-search`, `trsub-setting`, `subtitles` vb.) açıldığında, fadeout kapanış geri çağrısı yarıştığında veya JSON üretimi başarısız olduğunda `S.menu_open` `true` takılı kalıyor ve düğmeye basıldığında menü açılmadan geri dönüyordu.
  - Artık `trsub`, `uosc`'nin gerçek canlı menü durumunu (`user-data/uosc/menu/type`) doğrudan dinliyor. `trsub-menu` gerçekten ekranda değilse düğmeye basıldığında her koşulda menü açılır.
  - `uosc-search-cb` ve `uosc-setting-cb` içindeki `close` olayında menüyü zorla yeniden açma döngüsü/yarışı kaldırıldı; `close_menu()` artık tüm `trsub-*` menü tiplerini temizce kapatıyor.
  - `toggle_menu()` ve `uosc_push_menu()` `pcall` korumasına alındı; beklenmeyen bir hata olursa sessizce yutmak yerine `trsub.log`'a yazılır, OSD'de bildirilir ve `S.menu_open` asla takılı kalmaz.
- **Ek düzeltmeler:**
  - `mpv.conf` içindeki geçersiz `resume-playback-check-msg=no` satırı kaldırıldı (her açılışta oluşan mpv yapılandırma hatası giderildi).
  - Geçmiş konum takibindeki `mp.get_time()` hatası gerçek oynatma konumu (`time-pos`) ile düzeltildi.

### İndirilebilir dosyalar
- **`mpv-trsub-setup-1.4.1.exe`** — Windows x64 tam paket kurulum (`trsub` + `uosc 5.13.0` + dahili LAPSE ve alass/FFmpeg). Üzerine kur, `trsub.conf` korunur.
- **`mpv-trsub-1.4.1.zip`** — Taşınabilir tam paket (elle kurulum + kaynak).

---

## 🇬🇧 English

### Root Cause & Fix
- **Fixed the subtitle menu button (`文A` / `Ctrl+T`) intermittently stopping / failing to open:**
  - Previously, `trsub` relied solely on an internal `S.menu_open` boolean. Whenever `uosc` closed or replaced a menu without delivering a matching callback, when switching from secondary menus (`trsub-history`, `trsub-search`, `trsub-setting`, `subtitles`), during fadeout close races, or on JSON/build errors, `S.menu_open` stayed stuck at `true` and clicking the button returned early without opening the menu.
  - `trsub` now observes `uosc`'s authoritative live menu state (`user-data/uosc/menu/type`). If `trsub-menu` is not actually open on screen, clicking the button always opens it cleanly.
  - Removed the `ev.type == "close"` force-reopen race in `uosc-search-cb` and `uosc-setting-cb`, and updated `close_menu()` to close whichever `trsub-*` menu type is currently open.
  - Wrapped `toggle_menu()` and `uosc_push_menu()` in `pcall` with explicit logging to `trsub.log`, OSD error feedback, and guaranteed `S.menu_open = false` recovery so the button can never fail silently.
- **Additional fixes:**
  - Removed invalid `resume-playback-check-msg=no` option from `mpv.conf` (eliminated startup mpv config error).
  - Fixed history position tracking to record playback `time-pos` instead of process uptime (`mp.get_time()`).

### Downloads
- **`mpv-trsub-setup-1.4.1.exe`** — Windows x64 full-bundle installer (`trsub` + `uosc 5.13.0` + bundled LAPSE and alass/FFmpeg). Safe to install over an existing setup; preserves `trsub.conf`.
- **`mpv-trsub-1.4.1.zip`** — Portable full bundle (manual install + source).

---

# mpv-trsub v1.3.4 — Menü sadeleşti + kaynak düzeltmeleri (AltyaziDB 404 · Anizium) + sürümlü dosya adları

## 🇹🇷 Türkçe

### Bu sürümde ne var
- **Menü sadeleşti:** "Ayarlar ve araçlar" artık yalnızca **altyazı** ile ilgili. Görüntü profili, gece sesi, sahne işaretleri, intro atlama ve izleme geçmişi mpv tarafına taşındı (kısayollar aşağıda).
- **Sağ tık araç şeridi 9 → 7 buton:** "Altyazı klasörünü aç" ve "Seçili altyazıyı sil" şeritten çıkarıldı; ikisi de menüde duruyor.
- **Alt çubuktaki 5 sn geri/ileri butonları kaldırıldı** (0,5 sn butonları ve menü kaydırma duruyor).
- **AltyaziDB 404 düzeltildi:** 🔗 ikonu artık doğrulanmış giriş sayfasını açıyor; metin gerçek yolu söylüyor (giriş yap → Profil → "Geliştirici API" → yeni anahtar).
- **Anizium taşındı:** `x.anizium.co` HTTP 500 veriyor; web tabanı, başlıklar, menü bağlantısı ve `trsub.conf` notu **anizium.de** olarak güncellendi (API host'u `api.anizium.co` aynı).
- **İndirdiğin dosyaların adında sürüm yazıyor:** `mpv-trsub-setup-1.3.4.exe` ve `mpv-trsub-1.3.4.zip`. Sürüm tek yerde (`installer/mpv-trsub.nsi`) durur, adlar oradan üretilir; eski `mpv-trsub.zip` linkleri kırılmasın diye sürümsüz ZIP de yayında.

### Kısayollar (menüden çıkanlar mpv tarafında)
| İş | Kısayol |
|---|---|
| Görüntü profili | `Alt+G` — `W` / `E` / `C` / `Alt+0` aynen |
| Gece sesi ve diyalog | `Alt+N` aç/kapat, `Alt+Shift+N` kapat |
| Sahne işareti | `Alt+B` işaretle, liste menü > Sahne işaretleri |
| İntro / jenerik atlama | `Alt+I`; otomatik atlama `trsub.conf > intro_skip_auto=yes` |
| İzleme geçmişi ve favoriler | `Alt+H`; `mpv.conf > resume-playback=yes` |

### Doğrulama
**146 birim testi** · `tests/harness.py` TÜM TESTLER GEÇTİ · `tests/uosc_render_check.py` (alt çubukta 22 düğme; 5 sn butonlarının **yokluğu** ve taşınan 4 düğmenin **varlığı** test edilir) · Windows CI'da EXE derlendi, kurulum/kaldırma smoke testi geçti ve release varlıkları yüklendi.

### İndirilebilir dosyalar
- **`mpv-trsub-setup-1.3.4.exe`** — Windows x64 tam paket kurulum (trsub + uosc 5.13.0 + dahili LAPSE ve alass/FFmpeg). Üzerine kur, `trsub.conf` korunur.
- **`mpv-trsub-1.3.4.zip`** — Taşınabilir tam paket (elle kurulum + kaynak).
- Sürüm numarası `installer/mpv-trsub.nsi` içindeki `VERSION` satırından gelir; dosya adları `tools/version.py` ile oradan üretilir. Workflow girdisi boş bırakılırsa sürüm **oradan** okunur; girdi ile NSI uyuşmazsa CI hata verir (yanlış sürüm numarası yayınlanamaz).

---

## 🇬🇧 English

### What's in this release
- **Simplified menu:** "Settings & tools" now only holds **subtitle** conveniences. Image profiles, night audio, scene bookmarks, intro skipping and watch history moved to the mpv side (shortcuts below).
- **Right-click tool strip 9 → 7 buttons:** "Open subtitle folder" and "Delete selected subtitle" left the strip (both remain in the menu).
- **5-second seek buttons removed from the bottom bar** (0.5 s buttons and menu shifting remain).
- **AltyaziDB 404 fixed:** the 🔗 icon opens the verified login page and the text gives the real path (sign in → Profile → "Geliştirici API" → new key).
- **Anizium moved:** `x.anizium.co` returns HTTP 500; web base, headers, menu link and the `trsub.conf` note now use **anizium.de** (API host `api.anizium.co` unchanged).
- **Downloads carry the version in their name:** `mpv-trsub-setup-1.3.4.exe` and `mpv-trsub-1.3.4.zip`. The version lives in one place (`installer/mpv-trsub.nsi`) and all names are derived from it; the unversioned `mpv-trsub.zip` stays published so old links keep working.

### Shortcuts (what left the menu lives on the mpv side)
| Action | Shortcut |
|---|---|
| Image profile | `Alt+G` — `W` / `E` / `C` / `Alt+0` unchanged |
| Night audio and dialogue | `Alt+N` toggle, `Alt+Shift+N` off |
| Scene bookmark | `Alt+B` set, list under menu > scene bookmarks |
| Intro / credits skip | `Alt+I`; automatic via `trsub.conf > intro_skip_auto=yes` |
| Watch history and favourites | `Alt+H`; `mpv.conf > resume-playback=yes` |

### Verification
**146 unit tests** · `tests/harness.py` ALL TESTS PASSED · `tests/uosc_render_check.py` (22 buttons on the bottom bar; asserts the 5-second pair is **gone** and the 4 moved buttons are **present**) · Windows CI compiled the EXE, the install/uninstall smoke test passed and the release assets were uploaded.

### Downloads
- **`mpv-trsub-setup-1.3.4.exe`** — Full Windows x64 installer (trsub + uosc 5.13.0 + bundled LAPSE and alass/FFmpeg). Install over the old one; `trsub.conf` is preserved.
- **`mpv-trsub-1.3.4.zip`** — Portable full package (manual install + source).
- The version comes from the `VERSION` line in `installer/mpv-trsub.nsi`; file names are derived from it by `tools/version.py`. An empty workflow input reads it from there; a mismatch between input and NSI fails the build, so a wrong version can never be published.

---

# mpv-trsub v1.3.2 — Sistem kontrolü, ayrıntılı eşitleme paneli ve izleme kolaylıkları
> Bu sürüm, **v1.3.1 EXE'sindeki menü/sağ tık düzeltmelerinin üzerine** kurulur; hepsi içinde.

## 🇹🇷 Türkçe

### v1.3.1'den devralınan düzeltmeler (bu sürümde de var)
- **Menüdeki ölü satırlar düzeltildi** (`Sıradaki sonucu dene`, `Film / dizi ara…`, yerel altyazı satırları): Lua 5.1'de `local function` tanımından önce görünmediği için `download_item`, `select_local_sub`, `delete_subtitle_file` menü geri çağrısından erken çağrılıyor ve `attempt to call global ... (a nil value)` hatası sessizce yutuluyordu. İleri bildirim eklendi, hata sınıfı `tests/test_uosc_menu_dead_buttons.py` ile kilitlendi.
- **"Sıradaki sonucu dene" kalıcı olarak ölmüyor:** denenen sonuç listesi her yeni aramada sıfırlanıyor, hepsi denendiğinde nedenini söylüyor.
- **Arama akışından sonra menü cevapsız kalmıyor:** dönüşler her zaman `open-menu` gönderiyor.
- **Sağ tık araç şeridi geri geldi:** ↻ butonuna sağ tık ile açılan 9 butonlu şerit (`trsub-tools-open`); `1`–`9` ve fare ile çalışır, `Esc` kapatır.
- **Sessiz kalan her yol cevap veriyor:** var olmayan klasör, sayfası olmayan sonuç, bilinmeyen eylem ve tarayıcı açılamaması durumlarında OSD mesajı var. "Eşitleme sonrası Geri Al" de "zaten senkron" sonucunda tutarlı.

### Yeni: kontrol ve tanılama
- **Sistem kontrolü ekranı** (`Ayarlar ve araçlar > Sistem kontrolü`): Python sürümü/yolu, FFmpeg + ffprobe, arşiv araçları (7-Zip/WinRAR/tar), eşitleme motorları (LAPSE/alass/ffsubsync), desteklenen altyazı ve arşiv biçimleri, disk boş alanı ile `trsub_cache` ve video klasörüne yazma izni tek ekranda. Her uyarı satırı **ne yapılacağını** söyler. Aynı kontrol komut satırından: `python trsub.py syscheck --media "film.mkv"`.
- **Ayrıntılı eşitleme paneli** (`Eşitleme durumu`, Alt+D): seçili altyazı dosyası/izi (harici mi gömülü mü), dili ve biçimi, seçili ses izi, `sub-delay`, pozisyon/süre, sürerken **aşama ve geçen süre**, son eşitlemenin motoru/özeti/süresi, denenen motorlar ve sonuç özeti.
- **Altyazı uyum açıklaması**: her sonuç satırında ve `En iyi eşleşme` satırında sürüm/kaynak/bölüm/fps/süre uyumu kısa etiketle gösterilir ("sürüm aynı · bölüm aynı (güçlü)"), yanında **"senkron garantisi değildir"** uyarısı yer alır. `⋮ > bilgi` eylemi tam açıklamayı gösterir.
- **Dosya koruması**: indirilen altyazı hiçbir zaman var olan dosyanın üzerine yazmaz; aynı içerik tekrar indirilirse dosya çoğaltılmaz, OSD "zaten vardı, üzerine yazılmadı" der.

### Yeni: izleme kolaylıkları (hepsi Ayarlar ve araçlar altında)
- **Görüntü profili**: orijinal / sığdır / doldur / uzat tek menüden (`crop_stretch.set_profile`); eski W/E/C ve Alt+0 tuşları aynen çalışır.
- **Altyazı görünümü**: boyut, kenarlık, konum, renk paleti, "anime ASS stillerini koru" ve geçici gizleme.
- **Gece sesi ve diyalog**: hafif/orta/güçlü dinamik sıkıştırma ve tek satırda orijinal sese dönüş.
- **Akıllı sonraki bölüm**: klasördeki **en yakın sonraki** bölüm bulunur (S01E01 → S01E02), menüde bildirim + elle açma, isteğe bağlı otomatik geçiş sayacı (`next_episode_auto`, iptal: `trsub-next-cancel`).
- **İki altyazı aynı anda**: TR altta, EN üstte; iz seçimi, konum takası ve tek tuşla kapatma (`secondary-sid`).
- **Sahne işaretleri**: o anki zamanı kaydet, listeden atla, sil (hepsi `~~/trsub_extras.json`).
- **İntro/jenerik atlama**: başlangıç-bitişi işaretle, bölüm (chapter) başlıklarından otomatik çıkar, istenirse her oynatmada otomatik atla.
- **İzleme geçmişi ve favoriler**: son 40 dosya, favori listesi, **kaldığın yerden devam** satırı.
- **API anahtarı bulma yardımı**: SubSource/SuBDL/AltyaziDB/OpenSubtitles anahtar ekranlarında adım adım yol + "profil sayfasını aç" kısayolu.

### Değişenler
- Ana ekrana yalnızca **iki giriş** eklendi: `Eşitleme durumu` ve `Ayarlar ve araçlar`. Diğer her şey (görüntü, altyazı görünümü, çift altyazı, gece sesi, sonraki bölüm, işaretler, intro, geçmiş, sistem kontrolü) alt menülerde — video ekranı kalabalıklaşmadı, mevcut satırların yeri/sırası korundu.
- `uosc` yoksa ASS yedek menüde Tab (eşitleme paneli) ve Shift+Tab (ayarlar) ile aynı panellere erişilir. Tab/Shift+Tab'daki `switch_pane` nil hatası giderildi.
- Backend `1.2.12`, `trsub.conf` şablonuna `next_episode*`, `intro_skip_auto`, `resume_playback` seçenekleri eklendi; `input.conf`'a Alt+D / Alt+K eklendi (Alt+S eşitleme olarak korundu).
- **Doğrulama:** 103 birim testi, `tests/harness.py` (tüm testler geçti) ve `tests/uosc_render_check.py` yeşil.

### İndirilebilir dosyalar
- **`mpv-trsub-setup.exe`** — Windows x64 tam paket kurulum (trsub + uosc 5.13.0 + dahili LAPSE ve alass/FFmpeg). Çift tıkla, `mpv.net` klasörünü seç, bitti.
- **`mpv-trsub.zip`** — Kurulum EXE'si istemeyenler için taşınabilir tam paket (elle kurulum + kaynak).

> v1.3.1 kuruluysa doğrudan üzerine kur; `script-opts/trsub.conf` korunur.

---

## 🇬🇧 English

### Carried over from v1.3.1 (still included)
- **Dead menu rows fixed**: in Lua 5.1 a `local function` is invisible before its definition line, so `download_item`, `select_local_sub` and `delete_subtitle_file` were referenced above their definitions and produced a swallowed `attempt to call global ... (a nil value)`. Forward declarations added; the class is locked by `tests/test_uosc_menu_dead_buttons.py`.
- **"Try next result" no longer dies permanently**; the tried set resets on every search and the row explains when everything has been tried.
- **Buttons stay responsive after the search flow** (menu returns always use `open-menu`).
- **Right-click tool strip restored** (`trsub-tools-open`): 9 buttons, driven by `1`–`9` and mouse clicks, closed by `Esc`.
- **Every silent path now answers** with an OSD message; sync undo is consistent for "already synced".

### New: diagnostics
- **System check screen**: Python, FFmpeg/ffprobe, archive tools, sync engines, supported formats, free disk space and write permission for `trsub_cache` and the video folder — each warning tells you the fix. Also `python trsub.py syscheck --media "movie.mkv"`.
- **Detailed sync panel** (`Eşitleme durumu`, Alt+D): selected subtitle track/file (external or embedded), language/codec, audio track, `sub-delay`, position/duration, live phase + elapsed time, last sync engine/summary/duration, engines tried.
- **Match explanation**: version/source/episode/fps/duration compatibility shown next to the score, with an explicit "not a sync guarantee" note; `⋮ > info` shows the full breakdown.
- **File protection**: downloads never overwrite an existing subtitle; identical content is reused instead of duplicated.

### New: viewing conveniences (all under Settings & tools)
- Image profiles (original/fit/fill/stretch, single source of truth), subtitle appearance panel (size/border/position/color/ASS-style protection), night audio compression with one-tap revert, smart next episode (nearest next episode + optional auto-advance countdown), dual subtitles (TR bottom · EN top), scene bookmarks, intro/credits skipping (manual range, chapter detection, optional auto-skip), watch history & favorites with resume position, and an API-key help screen with step-by-step location and a "open profile page" shortcut.
- Only **two entries** were added to the main screen (`Eşitleme durumu`, `Ayarlar ve araçlar`); everything else lives in submenus. Backend `1.2.12`, new `trsub.conf` options, Alt+D/Alt+K shortcuts. 103 unit tests + harness all green.

### Downloads
- **`mpv-trsub-setup.exe`** — Full Windows x64 installer (trsub + uosc 5.13.0 + bundled LAPSE and alass/FFmpeg). Double-click, pick your `mpv.net` folder, done.
- **`mpv-trsub.zip`** — Portable full package for people who don't want the EXE installer (manual install + source).

> Install on top of v1.3.1 if you have it; `script-opts/trsub.conf` is preserved.

---

# mpv-trsub v1.3.0 — Temiz ana dal: basılı tutmalı alt kontrol çubuğu ve güncel kaynaklar

## 🇹🇷 Türkçe

### Bu sürümde neler var?
- **Ana dal (`main`) tamamen temizlendi ve son çalışan `mpv.net` kurulumuyla senkronize edildi:** Hatalı yüzen sağ-tık araç şeridi ve eski `TrsubToolsButton.lua` artıkları kaldırıldı.
- **Basılı tutmalı alt kontrol çubuğu (`TrsubHoldButton.lua`):** Alt çubuktaki `<<` (-5 sn), `<|` (-0.5 sn), `|>` (+0.5 sn), `>>` (+5 sn) düğmeleri tek tıkla altyazı dosyasını kaydırır, basılı tutunca `sub-delay` ile hassas anlık önizleme yapar. Yanında doğrudan `restore` (yedekten geri yükle), `folder_open` (klasörü aç) ve `delete` (seçili harici altyazıyı sil) düğmeleri bulunur.
- **Güncel sağlayıcılar ve `uosc` iyileştirmeleri:** `animekalesi_archive` sağlayıcısı, güncel `anizium.py`, `trsub.py`, `Controls.lua`, `cursor.lua` ve `menus.lua` ana dala aktarıldı.
- **Doğrulama:** 69 birim testi, `tests/harness.py` ve gerçek `uosc` alt çubuk çizim testi (`tests/uosc_render_check.py`) sıfır hata ile geçti.

---

## 🇬🇧 English

### Highlights
- **Clean `main` branch synced to the latest working `mpv.net` setup:** Removed the broken floating right-click toolbar and legacy `TrsubToolsButton.lua` artifacts.
- **Hold-to-preview bottom control bar (`TrsubHoldButton.lua`):** Dedicated `<<` (-5s), `<|` (-0.5s), `|>` (+0.5s), `>>` (+5s) buttons shift the subtitle file on click and preview fine `sub-delay` adjustments on hold, alongside direct `restore`, `folder_open`, and `delete` controls.
- **Updated providers & `uosc` integration:** Added `animekalesi_archive` and synced updated `anizium.py`, `trsub.py`, `Controls.lua`, `cursor.lua`, and `menus.lua`.
- **Verification:** All 69 unit tests, `tests/harness.py`, and real `uosc` bottom-bar rendering checks (`tests/uosc_render_check.py`) passed.

---

# mpv-trsub v1.2.9 — Yüzen araç şeridi, menü kontrastı ve kararlılık düzeltmeleri

## 🇹🇷 Türkçe

### Bu sürümde düzeltilenler
- **Yüzen araç şeridinin taşma/kayma hatası giderildi:** `draw_tools()` içindeki ASS olayları artık `\n` ile ayrılıyor ve tüm 9 araç ikonu `\an5` ile kendi düğme kutularının tam ortasına hizalanıyor. İkonların ve hover etiketinin koyu arka plan kutusunun dışına taşması tamamen çözüldü.
- **Menü ile yüzen araç şeridinin üst üste binmesi giderildi:** `trsub-menu` açıldığında açık araç şeridi otomatik kapanıyor; araç şeridi açıldığında ise açık `uosc` menüsü argümansız `close-menu` ile temizce kapatılıyor (`tools_bar` öğesindeki `keep_open` çakışması ve video değişiminde açık kalma durumu da düzeltildi).
- **Seçili altyazı satırlarının okunabilirliği düzeltildi:** Yerel ve çevrimiçi altyazı satırlarındaki sabit açık `\1c` renk zorlamaları kaldırıldı; artık `uosc`'un beyaz seçim çubuğunda başlık net siyah, alt satır okunaklı koyu gri görünüyor.
- **Tüm v1.2.1 eşitleme ve kurulum sağlamlaştırmaları korundu:** Windows Job Object + süreç ağacı temizliği (`taskkill /F /T`), yalnızca kurulum dizinini hedefleyen güvenli NSIS süreç durdurma ve büyük 4K Remux dosyaları için hızlı pencere eşitleme (`sync.py`) bu sürümde eksiksiz yer alıyor.
- **Doğrulama:** 75/75 birim testi (3 yeni UI regresyon testi dahil), `tests/harness.py`, Windows'ta taşınabilir hale getirilen `tests/uosc_render_check.py` ve gerçek `libmpv-2.dll` + `uosc v5.13.0` canlı oturum testi sıfır hata ile geçti.

---

## 🇬🇧 English

### Fixed in this release
- **Fixed floating tools bar layout overflow:** `draw_tools()` now joins ASS events with `"\n"` and centers all 9 vector icon glyphs with `\an5` inside their button cells, eliminating the horizontal overflow outside the dark bar.
- **Fixed menu / floating tools bar overlap:** Opening `trsub-menu` now closes the floating tools bar, opening the tools bar cleanly dismisses any open `uosc` menu (`close-menu` without args, removed conflicting `keep_open = true` on `tools_bar`), and file changes also dismiss the bar.
- **Fixed unreadable highlighted subtitle rows:** Removed hardcoded light `\1c` overrides from selectable subtitle rows so `uosc`'s white selection bar renders crisp dark text and readable sublines.
- **Preserved all v1.2.1 sync & installer hardening:** Windows Job Object process-tree cleanup, path-scoped NSIS process stop, and Fast 4K large-file window sync remain intact.
- **Verification:** 75/75 unit tests (including 3 new UI regression tests), `tests/harness.py`, cross-platform `tests/uosc_render_check.py`, and a live `libmpv-2.dll` + `uosc v5.13.0` smoke test all passed with 0 errors.

---

# mpv-trsub v1.2.7 — ↻ butonu artık görünüyor ve tıklamalar çalışıyor

## 🇹🇷 Türkçe

### Gördüğünüz şey: ↻ butonu HİÇ ÇİZİLMİYORDU

Ekran görüntünüzde alt çubukta şu sıra var: menü, altyazı, **çeviri**, boşluk,
geri al, ses, film. `undo` (geri al) ile `çeviri` arasında **bir buton eksik**:
trsub'un ↻ butonu. Görünmüyor çünkü **hiç çizilmiyordu**.

**Kesin sebep (kanıtla):** uosc'nin ana çizim döngüsü şöyle:

```lua
local result = element:maybe('render')
if result then ass:merge(result) end   -- SADECE dönen değeri ekrana basar
```

`TrsubToolsButton:render()` içinde `Button.render(self)` çağırıyordum ama
**sonucu `return` etmiyordum**. Yani çizim üretiliyor, sonra çöpe atılıyordu.
Butonun tıklama alanı (hitbox) vardı, ikonu yoktu → "buton yok, basilmiyor"
hissi. Düzeltildi: `return ass`.

Bunu uosc'yi gerçekten çalıştıran bir testle kanıtladım:

| | eski (v1.2.6) | yeni (v1.2.7) |
|---|---|---|
| `render()` dönüşü | `nil` | 131 karakter ASS çizimi |
| ikon | çizilmiyor | `\fnMaterialIconsRound-Regular…}sync` |
| konum | yok | `\pos(157,856)` |

### İkinci hata: ↻ butonuna sol tık Lua hatası veriyordu

`sync_active_subtitle` fonksiyonu dosyanın 2606. satırında tanımlıydı ama butonun
sol tık işleyicisi 1848. satırdaydı. Lua'da `local function` tanımından önce o isim
**nil**'dir → tıklayınca `attempt to call global 'sync_active_subtitle' (a nil value)`
hatası, yani hiçbir şey olmuyordu. İleri bildirim (forward declaration) eklendi.

### Çeviri butonu

Menü açma/kapama artık testli: basınca `open-menu` gidiyor (6 öğeli menü
açılıyor), ikinci basışta `close-menu`. Ölü buton yok.

### Yeni testler

- `tests/uosc_render_check.py` — **gerçek uosc'yi** (main.lua + Controls +
  Button + TrsubToolsButton) sahte mpv ortamında ayağa kaldırır, gerçek
  `uosc.conf`'u okur, `controls=` satırını uosc gibi parse eder ve şunları
  doğrular: buton yerleşimde var mı, kutusu sıfır mı, `render()` ASS döndürüyor
  mu, ikon `sync` mi, konum ekran içinde mi, sol/sağ tık doğru `script-message`
  gönderiyor mu, çeviri butonu menüyü açıyor mu.
- `tests/test_ui_clicks.py` — 5 test: çeviri menüsü açılıyor, ikinci basışta
  kapanıyor, sağ tık paneli çiziliyor, panel donmuyor, sol tık sessiz kalmıyor.
- Toplam: **69 birim testi** + harness + uosc render testi, hepsi geçiyor.

### Doğrulanan / doğrulanamayan

- ✅ uosc gerçekten çalıştırıldı: 20 kontrol yerleşiyor, `sync` ikonu çiziliyor.
- ✅ `render()` çıktısı: 131 karakter, doğru ikon ve konum.
- ✅ Sol tık → `trsub-sync-toggle`, sağ tık → `trsub-tools-open`, çeviri →
  `trsub-menu` → `open-menu`.
- ✅ Panel 1568×882 / 1280×720 / 1920×1080'de butonun tam üstünde.
- ✅ 69 birim testi + harness.
- ⚠️ Gerçek mpv.net penceresini ve Windows EXE'sini ben çalıştıramadım; EXE
  CI'da derleniyor. Kurup denemeniz gerekiyor.

---

## 🇬🇧 English

### What you saw: the ↻ button was NEVER DRAWN

Your screenshot shows the order: menu, subtitles, **translate**, gap, undo,
audio, video. Between `undo` and `translate` **one button is missing**: trsub's
↻ button. It is invisible because it **was never rendered**.

**Root cause (with proof):** uosc's render loop is:

```lua
local result = element:maybe('render')
if result then ass:merge(result) end   -- only the RETURNED value is drawn
```

My `TrsubToolsButton:render()` called `Button.render(self)` but **did not
`return` the result**. The drawing was produced and then thrown away. The
button had a click hitbox but no icon → "no button, doesn't respond". Fixed:
`return ass`.

Proven by a test that actually boots uosc:

| | before (v1.2.6) | after (v1.2.7) |
|---|---|---|
| `render()` returns | `nil` | 131-char ASS drawing |
| icon | not drawn | `\fnMaterialIconsRound-Regular…}sync` |
| position | none | `\pos(157,856)` |

### Second bug: left-clicking ↻ threw a Lua error

`sync_active_subtitle` was defined at line 2606 but the button's left-click
handler lived at line 1848. With `local function`, the name is **nil** at that
point → `attempt to call global 'sync_active_subtitle' (a nil value)` on every
click, i.e. nothing happened. Added a forward declaration.

### Translate button

Open/close is now tested: clicking sends `open-menu` (a 6-item menu opens),
clicking again sends `close-menu`. No dead buttons.

### New tests

- `tests/uosc_render_check.py` — boots **real uosc** (main.lua + Controls +
  Button + TrsubToolsButton) against a fake mpv, reads the real `uosc.conf`,
  parses `controls=` exactly like uosc, and asserts: the button is in the
  layout, its box isn't zero, `render()` returns ASS, the icon is `sync`, the
  position is on screen, left/right click send the right `script-message`, and
  the translate button opens the menu.
- `tests/test_ui_clicks.py` — 5 tests: menu opens, toggles closed, right-click
  panel renders, panel doesn't freeze, left click isn't silent.
- Total: **69 unit tests** + harness + the uosc render check, all passing.

### Verified / limits

- ✅ Real uosc executed: 20 controls lay out, the `sync` icon renders.
- ✅ `render()` output: 131 characters, correct icon and position.
- ✅ Left click → `trsub-sync-toggle`, right click → `trsub-tools-open`,
  translate → `trsub-menu` → `open-menu`.
- ✅ Panel sits right above the button at 1568×882 / 1280×720 / 1920×1080.
- ✅ 69 unit tests + harness.
- ⚠️ I could not run a real mpv.net window or the Windows EXE; the EXE is built
  in CI. Please install and check.

<details>
<summary>Önceki sürümler / Previous versions</summary>

# mpv-trsub v1.2.6 — Alt çubuktaki kayıp butonlar geri geldi

## 🇹🇷 Türkçe

### v1.2.5'te alt çubuktaki butonların çoğu kayboldu (DÜZELTİLDİ)

**Kesin sebep:** `script-opts/uosc.conf` içindeki `controls=` satırında, trsub
butonunun açıklamasında **virgül** vardı:

```
<video>trsub-sync?Altyazi araclari: sol tik = otomatik esitle, SAG TIK = arac paneli
                                                          ^ virgül -> uosc buradan böler
```

uosc bu satırı **virgülden** ayırıyor. Virgülden sonrasını ayrı bir buton sandı,
"unknown element kind" hatası verdi ve döngüden `break` ile çıktı. Sonuç: **o
noktadan sonraki hiçbir buton çizilmedi** — önceki bölüm, oynat/durdur, sonraki
bölüm, hız, ekrana uzat/kip, tam ekran. Ekranda yalnızca menü, altyazı ve çeviri
kalmıştı (ekran görüntüsündeki durum).

**Düzeltme:** açıklama artık virgülsüz. Doğrulandı: satır **22 kontrol** olarak
parse ediliyor, hepsi geçerli, butonların **tamamı** yerinde.

### v1.2.5'te yanlışlıkla silinenler geri getirildi

Geçen sürümde "satırdaki ikonu kaldır" talimatını yanlış uyguladım ve var olan
şeyleri sildim. Hepsi geri:

- Altyazı satırlarındaki **araç ikonu** (`tune`) geri geldi → tıklayınca
  kaydırma / klasör / sil paneli açılır.
- **"Diğer işlemler → Altyazı araçları"** menü satırı geri geldi.
- v1.2.5'in yeniliği olan **sağ tık paneli aynen duruyor**: alt çubuktaki ↻
  butonuna sağ tık = imlecin hemen üstünde araç paneli, sol tık = otomatik eşitle.

Üç yol da aynı paneli açar: satır ikonu, menü satırı, ↻ butonuna sağ tık.
**Hiçbir şey silinmedi, sadece eklendi.**

### thumbfast: "ERROR! install standalone mpv" uyarısı kaldırıldı

mpv.net mpv'yi gömülü (libmpv) çalıştırdığı için thumbfast alt süreç
başlatamıyordu ve her dosyada bu yazı çıkıyordu. Varsayılan olarak kapatıldı
(`script-opts/thumbfast.conf` → `disable=yes`). Önizleme isterseniz bağımsız bir
`mpv.exe` indirip o dosyada `disable=no` + `mpv_path=<yol>` yazın.

### Bu hata sınıfı artık testli

- `verify_controls_config_integrity()`: `controls=` satırını uosc ile **birebir
  aynı** biçimde parse eder; tanınmayan kind veya yanlış parametre sayısında
  hata verir; ayrıca "şu butonlar mutlaka bulunmalı" listesini denetler.
- Menü testi tersine çevrildi: satır ikonunun ve "Altyazı araçları" satırının
  **var olduğunu** doğruluyor (v1.2.5'te yokluğunu doğruluyordu).
- 64 birim testi + tüm harness testleri geçiyor.

### Doğrulanan / doğrulanamayan

- ✅ `controls=` parse: 22/22 geçerli, eski butonların tamamı yerinde.
- ✅ Lua sözdizimi: main.lua, Controls.lua, TrsubToolsButton.lua, thumbfast.lua.
- ✅ Panel geometrisi: butonun üstünde, imlecin üstünde, ekran içinde.
- ✅ 64 birim testi + harness.
- ⚠️ Gerçek mpv.net penceresini ve Windows ikilisini ben çalıştıramadım; ikili
  CI'da derleniyor. Kurup denemeniz gerekiyor.

---

## 🇬🇧 English

### Most bottom-bar buttons vanished in v1.2.5 (FIXED)

**Root cause:** the trsub tooltip inside `controls=` in `script-opts/uosc.conf`
contained a **comma**. uosc splits that line on commas, treated the remainder as
another button, logged "unknown element kind" and `break`-ed out of the loop — so
**no button after that point was drawn**: prev, play/pause, next, speed,
crop/stretch, fullscreen. Only menu, subtitles and translate survived (exactly
what the screenshot showed).

**Fix:** the tooltip has no comma now. Verified: the line parses into **22
controls**, all valid, every original button present.

### Restored what v1.2.5 deleted by mistake

Last release I misapplied "remove the row icon" and removed existing things.
All back:

- The per-row **tools icon** (`tune`) — opens the shift / folder / delete panel.
- The **"Other actions → Subtitle tools"** menu row.
- The v1.2.5 **right-click panel stays**: right-click ↻ = panel right above the
  cursor, left-click = auto sync.

All three paths open the same panel. **Nothing was removed, only added.**

### thumbfast: "ERROR! install standalone mpv" removed

mpv.net runs mpv as embedded libmpv, so thumbfast could not spawn its
subprocess and printed that error on every file. Disabled by default
(`script-opts/thumbfast.conf` → `disable=yes`). Want thumbnails? Install a
standalone `mpv.exe` and set `disable=no` + `mpv_path=<path>` there.

### This failure class is now tested

- `verify_controls_config_integrity()` parses `controls=` exactly like uosc,
  fails on unknown kinds / wrong parameter counts, and asserts the button
  inventory.
- The menu test is inverted: it now asserts the row icon and the tools row
  **exist**.
- 64 unit tests + the full harness pass.

### Verified / limits

- ✅ `controls=` parse: 22/22 valid, full original button set present.
- ✅ Lua syntax for all touched files.
- ✅ Panel geometry above the button and inside the screen.
- ✅ 64 unit tests + harness.
- ⚠️ I could not run a real mpv.net window or the Windows binary; the binary is
  built in CI. Please install and check.

<details>
<summary>Önceki sürümler / Previous versions</summary>

# mpv-trsub v1.2.5 (ESKI / OLD)

#### Türkçe

**Araç paneli artık doğru yerde.** Menü satırlarındaki fazladan butonlar kaldırıldı; tüm araçlar alt kontrol çubuğundaki **↻ senkron butonuna sağ tıklayınca hemen üstünde** açılan panelde.

### Nasıl çalışır

- **Alt çubuktaki ↻ butonu**: **Sol tık** = otomatik eşitle (eski davranış). **Sağ tık** = imlecin **hemen üstünde** 9 butonlu araç paneli.
- **Panel butona göre konumlanır**: yatayda tıkladığın butonun üzerine ortalanır (ekran kenarından taşmaz), dikeyde butonun 14 px üstünde durur. Açılış anındaki fare konumuna sabitlenir, böylece fare butonların üzerine binebilir.
- **Paneldeki 9 araç**: ↻ otomatik eşitle · ↺ eşitlemeyi geri al · ◀ 0,5 sn geri · ▶ 0,5 sn ileri · ◀◀ 5 sn geri · ▶▶ 5 sn ileri · 🕐 yedeğe dön · 📁 klasörü aç · 🗑 sil.
- **Hover**: farenin üstündeki buton yeşil vurgulanır, adı panelin hemen üstünde yazar.
- **Klavye**: panel açıkken `1`–`9` araçları çalıştırır, `Esc` / sağ tık kapatır.

### Değişenler

- **Menü satırları eski sade haline döndü**: altyazı satırlarında eylem ikonu yok; yalnızca indirilemeyen/sayfası olan sonuçlarda ↗ bağlantı ikonu kalır. "Diğer işlemler" altındaki "Altyazı araçları" satırı da kaldırıldı (panele artık ↻ butonundan erişiliyor).
- **uosc kontrol çubuğu**: eski `command:sync` butonu yerine trsub'ın kendi `toolbar` butonu (`elements/TrsubToolsButton.lua`) kullanılıyor — uosc'nin butonları yalnızca sol tık bölgesi kurduğu için sağ tık desteği bu elemanla eklendi.
- **Klasör ikonu** belirgin sekme çizgisiyle yeniden çizildi.

### Doğrulama

- 64 birim testi + Lua harness'ı geçti. Yeni testler: panel butonun **üstünde** mi ve **X aralığını kapsıyor** mu (sol/orta/sağ kenar için ayrı ayrı), menü satırlarında dağınık ikon kalmadı mı, uosc varken çift menü oluşuyor mu.
- Panel ASS çıktısı piksel olarak render edilip gözle kontrol edildi.
- **Doğrulanamadı**: gerçek mpv+uosc penceresinde elle sağ tıklama (bu ortamda GUI yok).

#### English

**The tool panel now opens in the right place.** The extra row buttons are gone; every tool lives in a panel that opens **directly above the ↻ sync button** in the bottom control bar when you right-click it.

### How it works

- **The ↻ button in the bottom bar**: **left click** = auto sync (unchanged). **Right click** = a 9-button tool panel **immediately above the cursor**.
- **The panel is anchored to the button**: horizontally centred on the button you clicked (never overflowing the screen edge), vertically 14 px above it. It is pinned to the pointer position captured at open time so the mouse can actually reach the buttons.
- **The 9 tools**: ↻ auto sync · ↺ undo sync · ◀ 0.5 s back · ▶ 0.5 s forward · ◀◀ 5 s back · ▶▶ 5 s forward · 🕐 restore backup · 📁 open folder · 🗑 delete.
- **Hover**: the button under the pointer highlights green with its name drawn just above the panel.
- **Keyboard**: with the panel open, `1`–`9` fire tools and `Esc` / right click closes it.

### Changes

- **Menu rows return to their clean state**: subtitle rows carry no action icons; only results with a page keep a ↗ link icon. The "Subtitle tools" row under "Other actions" is also gone (the panel is reached from the ↻ button now).
- **uosc control bar**: the old `command:sync` button is replaced by trsub's own `toolbar` button (`elements/TrsubToolsButton.lua`) — uosc buttons only register a left-click zone, so right-click support is added by this element.
- **Folder icon** redrawn with a visible tab.

### Verification

- 64 unit tests + the Lua harness pass. New tests assert the panel is **above** the button and **covers its X range** (left/centre/right-edge cases), that no scattered icons remain on menu rows, and that no double menu appears when uosc is present.
- The panel's ASS output was rendered to pixels and inspected visually.
- **Not verified**: hand right-clicking in a real mpv + uosc window (no GUI in this environment).

<details>
<summary>Önceki sürümler / Previous releases (v1.2.4 ve öncesi)</summary>

#### v1.2.2

#### Türkçe

Dahili **LAPSE + alass** altyazı eşitlemesinin (v1.2.0/1.2.1) üzerine elle kontrol mekanikleri eklendi: altyazıyı **kaydırma** ve **geri alma**, videoya **gömülü Türkçe altyazıyı çıkarma** (internet gerekmez), altyazı **klasörünü açma**, **sıradaki sonucu deneme** ve makine çevirisi filtresi.

#### Bu sürümde — yeni elle mekanikler

- **Kaydırma (kaba senkron)**: `[` / `]` 0.5 sn, `{` / `}` 5 sn. Otomatik eşitleme tutmadığında, dizüstü/sabit FPS farklarında ya da yalnız birkaç saniye kayan altyazılarda pratik. SRT/VTT/ASS/SSA desteklenir; **ASS'te yalnız `Dialogue:` satırları** değişir, stiller bozulmaz. İlk kaydırmada `<dosya>.bak` oluşur, sonrakiler ezmez.
- **Kaydırmayı geri al**: `b` veya menü eylemi; `.bak` yoksa ne yapılacağını söyleyen hata verir.
- **Gömülü Türkçe altyazıyı çıkar**: `e` veya menü. `ffmpeg -map 0:s:m:language:tur -c:s srt` ile MKV/MP4 içindeki TR izi `<video>.tr.gomulu.srt` olarak yazılır ve yüklenir. **Ağ gerekmez.** ffmpeg yoksa özellik sessizce devre dışı kalır; `trsub.conf: ffmpeg_path=` ile yol verilebilir (aksi hâlde PATH + mpv klasörü taranır).
- **Gömülü altyazı tespiti**: dosya açılışında `ffprobe` ile TR iz kontrol edilir, varsa menü bildirir (yeni ağ isteği yok, yerel çağrı).
- **Altyazı klasörünü aç**: `O` / menü / her satırın eylem ikonu. Windows `explorer`, macOS `open`, Linux `xdg-open`. (Önceki sürümlerdeki `mpv run` yolu Windows'ta kırıktı.)
- **Sıradaki sonucu dene**: `n` veya menü. Otomatik indirme başarısız olursa zincir otomatik devam eder, sonuç tükenince durur.
- **Çift yükleme engeli**: aynı dosya yüklüyse ikinci kere `sub-add` edilmez, mevcut iz seçilir.
- **Makine çevirisi filtresi**: tek tıkla MT sonuçları gizlenir/gösterilir.
- **Log erişimi ve rotasyon**: menüden `trsub.log` açılır; 2 MB üstünde `trsub.log.1`'e döner.

#### Bu sürümde — kaynaklar

- **Resmî AltyaziDB API (`altyazidb_api`)**: `altyazidb.com/api/v1` + `X-API-Key`; `fps`, video **süresi**, `PAKET` sezon paketi, `ai_ceviri`, `forced`, `hearing_impaired`, `translator_note`. Anahtarsızsa sessizce atlanır, `altyazidb` adaptörü çalışmaya devam eder.
- **Süre sinyali**: mpv `duration` ile ±2 sn eşleşme güçlü puan artışı, 30 sn üstü sapma ceza.
- **turkcealtyazi.org 3 kademeli arama**: IMDb ID → başlık+yıl → `/filtre.php`.

#### Düzeltmeler

- v1.2.1'in tüm kararlılık işleri dahil: Windows Job Object ile yetim süreç temizliği, yükseltmede dosya kilidi düzeltmesi, büyük 4K Remux hızlı eşitleme + `sync_timeout`.

#### Doğrulama

- **64 birim testi** geçti (14'ü yeni `tests/test_local_mechanics.py`: SRT/VTT/ASS kaydırma, tek yedek, sıfırda kırpma, geri alma, sahte ffmpeg/ffprobe ile uçtan uca çıkarma; 5'i v1.2.x senkron motoru).
- Lua harness (mpv taklidi, menü + arama + indirme + yeni menü satırları): **TÜM TESTLER GEÇTİ**.
- Gerçek ffmpeg indirilemedi (bu ortamda release asset'leri TLS kapalı); kod yolu sahte araçlarla test edildi. Canlı AltyaziDB API çağrısı da yapılamadı; sözleşme resmî v1.7.0 dokümanına göre.

##### İndirilebilir dosyalar

- **`mpv-trsub-setup.exe`** — Tam Windows kurulum paketi (dahili eşitleme motorları dahil).
- **`mpv-trsub.zip`** — Elle kurulum ve kaynak paketi.

#### English

On top of the built-in **LAPSE + alass** sync (v1.2.0/1.2.1), this release adds manual controls: **shifting** subtitles with undo, **extracting embedded Turkish subtitles** (no network), **opening the subtitle folder**, **trying the next result**, and a machine-translation filter.

#### Manual mechanics

- **Shift (coarse sync)**: `[` / `]` for 0.5 s, `{` / `}` for 5 s. SRT/VTT/ASS/SSA supported; in ASS **only `Dialogue:` lines** are touched, styles stay intact. The first shift writes `<file>.bak`, later shifts never overwrite it.
- **Undo the shift**: `b` or the menu action.
- **Extract embedded Turkish subtitles**: `e` / menu, using `ffmpeg -map 0:s:m:language:tur -c:s srt`. **No network.** Disabled silently when ffmpeg is missing; `trsub.conf: ffmpeg_path=` pins the path (PATH and the mpv folder are searched otherwise).
- **Embedded-track detection**: `ffprobe` runs on file load and the menu reports a Turkish track.
- **Open subtitle folder**: `O` / menu / per-row action (`explorer`, `open`, `xdg-open`).
- **Try the next result**: `n` / menu; failed automatic downloads fall through to the next best result.
- **No duplicate loads**, **MT filter toggle**, **log access + 2 MB rotation**.

#### Sources

- **Official AltyaziDB API (`altyazidb_api`)** with `X-API-Key`: `fps`, release **duration**, `PAKET` packs, `ai_ceviri`, `forced`, `hearing_impaired`, `translator_note`; skipped silently without a key.
- **Duration signal**: ±2 s match is strongly rewarded, drift over 30 s penalised.
- **turkcealtyazi.org**: IMDb → title+year → `/filtre.php`.

#### Fixes

All v1.2.1 stability work is included: Windows Job Object orphan-process cleanup, upgrade file-lock fix, fast 4K Remux sync and `sync_timeout`.

#### Verification

- **64 unit tests** pass (14 new in `tests/test_local_mechanics.py`, 5 sync-engine tests from v1.2.x).
- Lua harness: **all tests passed**, including the new menu rows.
- Real ffmpeg could not be downloaded here; the path was exercised with fake binaries. Live AltyaziDB calls were not possible either.

---

#### v1.2.1

#### Türkçe

Altyazı eşitleme süreç yönetimi, yükseltme dosya kilidi ve büyük 4K Remux uyumluluğu için kararlılık güncellemesi.

#### Bu sürümdeki düzeltmeler

- **Yetim süreç (zombie) temizliği (`sync.py`):** Windows Job Object (`JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE`) ve PID ağacı temizliği (`taskkill /F /T /PID`) eklendi. Eşitleme iptal edildiğinde, video kapatıldığında veya zaman aşımı olduğunda **yalnızca bu eşitleme işinin başlattığı alt süreç ağacı** (`lapse.exe`, `alass-cli.exe`, `ffmpeg.exe`) anında sonlandırılır; diğer uygulamalara dokunulmaz.
- **Yükseltmede kilitli dosya hatası giderildi (`installer/mpv-trsub.nsi`):** Kurulum EXE'si dosyaları yazmadan önce yalnızca kendi hedef klasöründen (`$INSTDIR\scripts\trsub\bin\`) çalışan eski motor süreçlerini durdurur; sistemdeki diğer uygulamalara dokunmaz.
- **Büyük 4K Remux hızlandırması + ayarlanabilir zaman aşımı:** 15 GB üzeri büyük 4K Remux dosyalarda önce ilk 12 dakikalık ses penceresiyle hızlı LAPSE ölçümü yapılır (`solid` sonuç bulunursa tüm altyazıya anında uygulanır; 71.2 GB *John Wick 3* 4K BDRemux üzerinde **12.1 saniyede** doğrulandı; emin olunmazsa tam taramaya düşer). Varsayılan `sync_timeout` `360` saniyedir (`trsub.conf`'tan değiştirilebilir).
- `v1.2.0` içindeki dahili LAPSE v2.6.0 + alass v2.0.0/FFmpeg eşitleme, tek tıkla Geri Al (`Alt+Z`) ve tüm Türkçe altyazı sağlayıcıları dahildir.

##### İndirilebilir dosyalar

- **`mpv-trsub-setup.exe`** — Windows x64 tam paket kurulum (trsub + uosc v5.13.0 + dahili LAPSE & alass/FFmpeg + tüm eklentiler).
- **`mpv-trsub.zip`** — Tüm dahili motorlar ve kaynak kodlar dâhil taşınabilir tam paket.

---

#### English

Stability update for subtitle sync process cleanup, installer upgrade file locks, and large 4K Remux files.

#### What's fixed

- **Zero orphan sync processes (`sync.py`):** Added Windows Job Object (`JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE`) + PID-tree termination (`taskkill /F /T /PID`). On cancel, video close, or timeout, **only the child process tree spawned by that sync job** is terminated immediately without affecting any other application.
- **Path-scoped installer unlock (`installer/mpv-trsub.nsi`):** Before overwriting binaries, the installer stops only processes running from its own `$INSTDIR\scripts\trsub\bin\` directory, preventing locked-file errors without touching unrelated processes.
- **Fast 4K Remux window sync + configurable timeout:** For files >= 15 GB, extracts a fast 12-minute audio window for LAPSE measurement (verified on a 71.2 GB 4K BDRemux in **12.1s**; falls back to full scan if not `solid`). Default `sync_timeout` raised to `360`s (configurable in `trsub.conf`).
- Includes all `v1.2.0` features (bundled LAPSE v2.6.0 + alass v2.0.0/FFmpeg, 1-click Undo, and all Turkish subtitle providers).

#### Downloads

- **`mpv-trsub-setup.exe`** — Full Windows x64 bundle installer.
- **`mpv-trsub.zip`** — Full portable archive including bundled sync engines.

</details>

</details>

</details>


</details>


</details>
