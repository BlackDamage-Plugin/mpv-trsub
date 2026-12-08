# trsub — Devir Teslim Notu (Handoff)

Bu klasörü devralan kişi/ajan için 5 dakikalık özet. Ayrıntılar: `MPV_ENV.md` (gerçek mpv.net / uosc v5.13.0 ortamı ve kurallar), `PLAN.md` (mimari/kararlar), `TASKS.md` (yapılacaklar),
`RESEARCH.md` (site/API bulguları), `README.md` (kullanıcı belgesi).

## English brief (for an AI agent)

- **READ `MPV_ENV.md` FIRST!** The user's full `%APPDATA%\mpv.net` setup — including the exact **`uosc v5.13.0`** source (`scripts/uosc/`), `mpv.conf`, `input.conf`, `script-opts/uosc.conf`, `fonts/`, and all companion Lua scripts (`crop_stretch.lua`, `autoload.lua`, `quality-menu.lua`, `sponsorblock.lua`, `thumbfast.lua`) — is mirrored in this repo. Always verify `uosc` APIs against `scripts/uosc/elements/Menu.lua` instead of guessing (e.g., `on_search = "callback"`, never a table; never add `#!` or `#menu:` to `input.conf`; Windows `libmpv` does not support `stdin_data` and cancels `playback_only = true` subprocesses in idle mode).
- **What:** Full Windows `mpv.net` bundle + `trsub` subtitle plugin. Active providers: local cache, AltyaziDB, OpenSubtitles v3, TurkceAltyazi, SubDL, SubSource, SubtitleCat. The plugin scores release/season/episode/fps, renders a clickable `uosc` menu, downloads and extracts subtitle archives, selects the matching episode, saves and loads it. Lua front-end (`scripts/trsub/main.lua`) + Python 3 stdlib back-end (`scripts/trsub/backend/`), one subprocess per provider, JSON passed via temp file `argv[1]`.
- **State (user-reported and sandbox-tested 2026-12-07):** User reports real Windows `mpv.net 7.1.2.0` + `libmpv 0.41` + `uosc v5.13.0` checks including idle search and click-to-delete. UI now has explicit mouse-clickable search/save/cancel controls; API keys are not prefilled, trim surrounding whitespace, and are labeled unverified until tested. Saving runs verification-only. Dead or consistently inaccessible providers AniSub, PlanetDP, Onsraman and Podnapisi were removed from the registry and defaults. Added SubSource as an API-keyed provider based on current MPV Subfinder API integration; its schema/auth/download contract is mock-tested, not live-tested here. Active providers: cache, AltyaziDB, OpenSubtitles, TürkçeAltyazı, SubDL, SubSource, SubtitleCat. This agent cannot access the user's `%APPDATA%\\mpv.net` or reproduce Windows GUI tests.
- **Do first:** on a machine with internet, run `python scripts/trsub/backend/trsub.py selftest` then
  `python scripts/trsub/backend/trsub.py search "Ballerina.2025.1080p.BluRay.x264.AAC5.1-[YTS.MX].mp4" --json`.
  Test currently active providers on Windows; start with `turkcealtyazi`, keyless OpenSubtitles v3, and key-enabled SubSource/SubDL. Source API schemas except SubSource's mocked contract remain tied to current endpoint behavior. Then test inside real mpv.net on Windows (current follow-ups in `TASKS.md` §B).
- **New in v1.3.1 (backend 1.2.12):** a "system check" screen (`Ayarlar ve araçlar > Sistem kontrolü`, backend `cmd_system_check`, CLI `trsub.py syscheck --media X`), a detailed sync panel (`Eşitleme durumu`, last sync payload kept in `S.last_sync_result`), per-result match explanation (`core.release_fit` → `fit` on every search/download result, with an explicit "not a sync guarantee" hint), and file protection (`core.write_subtitle_info` → `protection`/`same_content`/`overwrite_protected`; nothing is ever overwritten). Viewing extras live in a new `Ayarlar ve araçlar` uosc submenu built by `build_extras_menu()` in `main.lua`, persisted in `~~/trsub_extras.json` (`bookmarks`, `intro`, `history` incl. `pos` for resume, `favorites`). Image profiles go through `crop_stretch/set_profile` (W/E/C kept). Dual subtitles use mpv `secondary-sid`. **Keep the main menu additive:** the harness pins the exact children of "Diğer işlemler" and the "Film / dizi ara…" label; new entries belong in the extras submenu.
- **Contracts you must keep:** provider module interface (`NAME, LABEL, search(http,q,cfg) -> [item]`, `download(http,item,cfg) -> (bytes, filename)`),
  item keys, backend JSON (see `PLAN.md` §3), output naming `<base>.tr.srt` / `<base>.tr.<label>.srt`, Lua 5.1 compatibility, stdlib-only Python.
- **Dead-button lesson (2026-12-08):** In Lua 5.1 a `local function` is invisible before its definition line. `download_item`, `select_local_sub`, and `delete_subtitle_file` were used by the uosc menu callback above their definitions, so `Sıradaki sonucu dene` / `Film / dizi ara…` / local-subtitle rows threw `attempt to call global '...' (a nil value)` — invisible in the log, a dead button for the user. They are now forward declared at the top. `tests/test_uosc_menu_dead_buttons.py` (source scan + every row/action must react) and `tests/test_tool_strip.py` (right-click ↻ strip) lock both classes. Any new function used by a menu/key handler **must** be added to the forward-declaration block.
- **Link lesson (2026-12-08):** `altyazidb.com/profil` returns **404** (site moved to DLE; profiles are `/user/<name>/` behind a login) and `x.anizium.co` returns **HTTP 500** (Anizium moved to `anizium.de`). User-facing URLs now come from single constants (`ALTYAZIDB_KEY_PAGE`, `PROVIDER_SITES`) and `tests/test_dead_links.py` blocks verified-dead URLs in code/config/docs. **Never ship a URL without fetching it at least once.**
- **CI/YAML lesson (2026-12-08):** a step `name:` containing a colon (`- name: Resolve version (single source: ...)`) is invalid YAML; GitHub then reports only *"This run likely failed because of a workflow file issue"* with **zero steps and no logs**. Validate first (`python -c "import yaml;yaml.safe_load(open('.github/workflows/build-installer.yml'))"`); `tests/test_version_naming.py` now parses the workflow and forbids `:` in step names. The publish step is idempotent: an existing tag stops the step (`replace_existing_release=true` rebuilds it), so a re-run never fails CI with *release already exists*. Version names come from one place: `installer/mpv-trsub.nsi` → `tools/version.py` → EXE/ZIP/artifact/release assets.
- **Released (2026-12-08):** **v1.3.4** — https://github.com/BlackDamage-Plugin/mpv-trsub/releases/tag/v1.3.4 with `mpv-trsub-setup-1.3.4.exe` (31,025,299 B), `mpv-trsub-1.3.4.zip` (45,123,392 B) and legacy `mpv-trsub.zip`, built from `main` `d038194`.
- **v1.4.0 YAYINDA (2026-12-08):** https://github.com/BlackDamage-Plugin/mpv-trsub/releases/tag/v1.4.0 — `mpv-trsub-setup-1.4.0.exe` (31,028,177 B), `mpv-trsub-1.4.0.zip` (45,143,042 B), `mpv-trsub.zip` (45,143,042 B); CI (Windows runner) derledi, kurulum/kaldırma smoke testlerini geçti ve release'i yayınladı. Not: tag, çalıştırılan dal commit'ine (`34f6548`) kondu; `main` ileride bu dalı merge ederse içerik aynı kalır.
- **v1.4.0 sürüm detayları:** sürüm `installer/mpv-trsub.nsi` → `1.4.0`; `RELEASE_NOTES.md` yeniden yazıldı (TR + EN: sade menü, kara liste, arama paleti, HI, otomatik yükseltme, ölü menü düzeltmeleri, 169 test). `python tools/package.py` ile `mpv-trsub-1.4.0.zip` + sabit adlı `mpv-trsub.zip` üretildi (eski `mpv-trsub-1.3.4.zip` depodan çıkarıldı; release varlığı olarak duruyor). Yayın: `gh workflow run build-installer.yml` → `version=1.4.0`, `publish_release=true` (workflow tag'i çalıştırılan commit'e koyar, `mpv-trsub.zip`'i de yükler).
- **Known gaps:** User-reported Windows checks have not been reproduced in the sandbox; provider availability varies by region and time. RAR extraction remains unverified here (no 7z in sandbox). SubSource is explicitly experimental and mock-only. The Windows installer source has not yet been compiled or run; third-party maintenance, bot challenges, and API access cannot be guaranteed by code.
- **Language:** the user communicates in informal Turkish; docs and UI strings are Turkish. Keep UI strings Turkish.

## Türkçe özet

### Ne var?
- `MPV_ENV.md` → Gerçek Windows `mpv.net 7.1.2.0` + `libmpv 0.41` + `uosc v5.13.0` ortam belgesi ve değiştirilmemesi gereken kurallar.
- `scripts/trsub/` → TR altyazı eklentisi (Lua + Python).
- `scripts/uosc/`, `fonts/`, `scripts/*.lua`, `mpv.conf`, `input.conf`, `script-opts/uosc.conf` → Kullanıcının tam `mpv.net` arayüzü ve tüm eklentileri (tek tık kurulum + tutarlı geliştirme için).
- `script-opts/trsub.conf` → ayar şablonu (API anahtarları, DoH, proxy burada).
- `scripts/trsub.lua` + `scripts/trsub/` → trsub mpv auto-load shim ve backend. `scripts/uosc.lua` → bundled uosc için top-level auto-load entry point. `KURULUM.bat` + `install-windows.ps1` → Windows kurulum betikleri. `installer/mpv-trsub.nsi` + `.github/workflows/build-installer.yml` → NSIS EXE üretim kaynağı; mevcut checkout'ta doğrulanmış EXE artifact'ı yok.
- `tests/` → `harness.py` + network tests + SubSource mocked API contract tests.
- `mpv-trsub.zip` → yukarıdakilerin tamamının paketlenmiş hali.

### Nasıl çalıştırılır / test edilir?
```bash
# ayrıştırma
python scripts/trsub/backend/trsub.py parse "Severance.S02E07.1080p.WEB.H264-SuccessfulCrab.mkv"
# ortam + site erişim testi
python scripts/trsub/backend/trsub.py selftest -c script-opts/trsub.conf
# arama (tüm sağlayıcılar) ve 1. sonucu indir
python scripts/trsub/backend/trsub.py search "Ballerina.2025.1080p.BluRay.x264.AAC5.1-[YTS.MX].mp4" -c script-opts/trsub.conf
python scripts/trsub/backend/trsub.py search "…" -p turkcealtyazi,subdl --get 1 --dest /tmp
# Lua + Python uçtan uca (sahte mpv)
pip install lupa && python tests/harness.py
```

### İlk yapılacak 3 şey
1. **v1.3.1 yeni özelliklerini gerçek Windows/mpv.net oturumunda dene:** sistem kontrolü, eşitleme paneli (geçen süre), gece sesi, çift altyazı (TR+EN), intro atlama, sahne işaretleri, kaldığın yerden devam. Sandbox'ta libmpv GUI yok; bunlar yalnız sahte mpv (harness) ile doğrulandı.
2. Windows'ta gerçek mpv.net ile kurulum ve uçtan uca test; NSIS workflow'undan artifact üret, gerçek mpv.net kurulumunu sınayıp ancak ondan sonra EXE'yi yayınla. `±0.1 sn` hassas kaydırma ve geçen süre sayacı da bu turda doğrulanmalı.
3. Aktif sağlayıcıları gerçek ağda ve gerekli API anahtarlarıyla doğrula (SubSource hâlâ canlı test bekliyor); sonuçlara göre `auto_min_score` ince ayarı.

### v1.4 — arayüz sadeleştirmesi (2026-12-08)
Ana menü **8 satır**: en iyi eşleşme · film/dizi ara · **Sonuçlar (N)** · eşitleme durumu · ayarlar ve araçlar · diğer işlemler · ağ/API ayarları · **İndirilenler (N)**.
Sağlayıcı sonuçları ana ekranda değil, `Sonuçlar` alt menüsünde kaynak kaynak gruplanır (`Sonuçlar > AltyaziDB (9) > satır`); yerel `.tr` dosyaları `İndirilenler` altında; hata/atlanan kaynaklar (`Kaynak durumu`) ve kara liste yönetimi `Sonuçlar` altında. Ayrıntılı gerekçe: `UI_REDESIGN.md`.

- **Menü araması:** `search_style="palette"`, `search_submenus=true` → yazmaya başlayınca tüm alt menülerde filtre. `on_search` callback'i ile birlikte kullanılmaz.
- **Kara liste:** `~~/trsub_extras.json` → `blacklist` (girdi: `{key="sağlayıcı|id", label, ts}`; eski düz metin anahtarlar okunur). `all_items`, `best_item`, `build_rows`, `build_uosc_menu` filtreler. Satır `⋯` → `blacklist`; `Sonuçlar → Kara liste (N)` içinde `bl_<n>` + `unblacklist` ve `clear_blacklist`. Yardımcılar `local save_extras` **ileri bildirimi** olmadan çalışmaz (Lua 5.1).
- **Kararlı satır anahtarı:** `item_<sağlayıcı>_<sanitize(id|release)>` — sıra numarası yok, liste değişince tıklama kaymaz. Tanınmayan değer gelirse OSD ile uyarı (sessiz tıklama yok).
- **ASS yedeği** (uosc yok): kaynak başına ilk 3 sonuç + `… +N sonuç (uosc menüsünde tamamı)`.
- **Birleşik kart:** "Sıradaki sonucu dene" ayrı satır değil, "En iyi eşleşme" kartının eylemi (`value="best", action="try_next"`). Uosc-cb'de `value="try_next"` yolu geriye dönük uyum için korunur. **Kaynak durumu** ve **Kara liste** grupları `Sonuçlar` altına taşındı → ana ekran 8 satır.
- **HI filtresi:** `S.hide_hi` (+`hide_hi` ayarı) · `hidden_by_filter(it)` tek yerden MT+HI süzer (menü, ASS listesi, `all_items`, sayaç).
- **Kara liste yönetimi:** girdiler `{key,label,ts}`; eski düz metin anahtarlar okunur. `blacklist_entries()` / `blacklist_remove_at(idx)` / `clear_blacklist()`. Menüde `bl_<n>` + `unblacklist`.
- **Puan hafızası + yükseltme:** indirme sonrası `~~/trsub_extras.json → scores[media]` yazılır; `auto_upgrade` (varsayılan **no**) + `auto_upgrade_margin` ile "belirgin daha iyi" sonuç otomatik indirilir (dosya başına bir kez, `S.upgraded_for`).
- **Eşik altı otomatik eşitleme:** `auto_sync_below` (varsayılan 0 = kapalı). İndirme sonrası puan eşiğin altındaysa 1,5 sn sonra `sync_active_subtitle()` çağrılır.
- Testler: `test_local_subtitle_row_is_not_a_lua_error` alt menüleri özyinelemeli tarar; `tests/test_ui_v14_features.py` kara liste + HI filtresini uçtan uca doğrular; `tests/test_audit_contracts.py` **açılan her uosc menüsünün `callback` taşımasını** (ölü menü sınıfı), Lua 5.1 `goto` yasağını, Lua↔Python sağlayıcı listesi eşitliğini ve `trsub.conf` ↔ `o.*` eşleşmesini kilitler; `tests/test_provider_contracts.py` 16 sağlayıcıyı ağsız çökme testinden geçirir; `tests/test_archive_limits.py` zip bomb sınırlarını doğrular. `pip install lupa pyyaml` sonrası tam paket **162 test** yeşil. Denetim raporu: `AUDIT.md`.

### Dokunurken dikkat
- `main.lua` **Lua 5.1 uyumlu** kalmalı (goto yok, `for` değişkenine atama yok, integer bölme yok).
- **İleri bildirim kuralı:** Menü/tuş geri çağrılarında kullanılan yerel fonksiyonlar, tanımlarından önce `local a, b, c` satırıyla bildirilmeli. Aksi halde çağrı `nil`'e gider, hata log kuyruğunda kaybolur ve kullanıcı için "buton çalışmıyor" olarak görünür. `python3 -m unittest tests.test_uosc_menu_dead_buttons` bunu kaynaktan yakalar.
- Menüde yeni bir satır/eylem eklerken `tests/test_uosc_menu_dead_buttons.py::test_every_row_reacts` her satırın ve her ikonun görünür tepki verdiğini doğrular; sessiz bırakmayın.
- Python tarafında **pip paketi ekleme** (requests, bs4 vb. yok); 3.7 uyumluluğu (walrus yok, `list[str]` tip imleri yok).
- Sağlayıcı eklerken `providers/__init__.py` `ALL` listesine ekle ve `trsub.conf` açıklamasına yaz.
- **Workflow YAML:** adım adlarında `:` kullanma (tırnaksız YAML'ı bozar, CI "workflow file issue" ile sıfır adımda düşer). `tests/test_version_naming.py` bunu denetler; sürüm adları tek kaynaktan (`installer/mpv-trsub.nsi` → `tools/version.py`) üretilir.
- Onsraman çevirileri yeniden dağıtılmaz; eklenti yalnızca yerel indirir.
- Kullanıcı mesajları/OSD Türkçe; loglar `~~home/trsub.log`.

### Oturum geçmişi (kısa)
1. Kullanıcı Ballerina (2025) BluRay için Türkçe altyazı istedi → Onsraman bulundu, linkler verildi.
2. Hangi sitelerden geldiği + ücretsiz Türkçe altyazı sitelerinin listesi verildi.
3. "mpv.net'te dosya açınca bütün siteleri otomatik tarayıp indiren eklenti yapabilir miyiz?" → bu proje.
4. Araştırma → mimari → backend → 8 sağlayıcı → Lua ön yüz → çevrimdışı testler → belgeler → zip.
