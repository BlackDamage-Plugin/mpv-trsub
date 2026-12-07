# trsub — Devir Teslim Notu (Handoff)

Bu klasörü devralan kişi/ajan için 5 dakikalık özet. Ayrıntılar: `MPV_ENV.md` (gerçek mpv.net / uosc v5.13.0 ortamı ve kurallar), `PLAN.md` (mimari/kararlar), `TASKS.md` (yapılacaklar),
`RESEARCH.md` (site/API bulguları), `README.md` (kullanıcı belgesi).

## English brief (for an AI agent)

- **READ `MPV_ENV.md` FIRST!** The user's full `%APPDATA%\mpv.net` setup — including the exact **`uosc v5.13.0`** source (`scripts/uosc/`), `mpv.conf`, `input.conf`, `script-opts/uosc.conf`, `fonts/`, and all companion Lua scripts (`crop_stretch.lua`, `autoload.lua`, `quality-menu.lua`, `sponsorblock.lua`, `thumbfast.lua`) — is mirrored in this repo. Always verify `uosc` APIs against `scripts/uosc/elements/Menu.lua` instead of guessing (e.g., `on_search = "callback"`, never a table; never add `#!` or `#menu:` to `input.conf`; Windows `libmpv` does not support `stdin_data` and cancels `playback_only = true` subprocesses in idle mode).
- **What:** Full 1-click Windows `mpv.net` bundle + `trsub` Turkish subtitle plugin that auto-searches across 10 sources (`cache`, `altyazidb`, `opensubtitles`, `turkcealtyazi`, `subdl`, `subtitlecat`, `anisub`, `planetdp`, `onsraman`, `podnapisi`), scores results against release name/season/episode/fps, renders a color-coded clickable `uosc` menu with hover delete, downloads (zip/rar/7z aware), picks the right episode from season packs, writes `<video>.tr.srt`/`.tr.ass` next to the video and loads it. Lua front-end (`scripts/trsub/main.lua`) + Python 3 stdlib back-end (`scripts/trsub/backend/`), one subprocess per provider, JSON passed via temp file `argv[1]`.
- **State (user-reported and sandbox-tested 2026-12-07):** The user reports real Windows `mpv.net 7.1.2.0` + `libmpv 0.41` + `uosc v5.13.0` verification, including idle title search (`Ballerina 2025`, 15 results), click-to-delete, subtitle searches for movie/TV/anime examples, and local package installation. The latest UI pass adds explicit mouse-clickable `Başlığı ara`, `İptal`, `Kaydet ve kaynakları doğrula` and settings-cancel actions; API key input no longer pre-fills an existing secret in either uosc or mp.input, warns that input appears as plain text while editing, and trims surrounding whitespace before saving. Configured keys are labeled as entered but unverified until a provider test runs. Enter/magnifier remains supported. Saving settings now runs verification-only (no subtitle download). The harness asserts these callback flows, including explicit-button and Enter submission. This agent cannot access the user's `%APPDATA%\mpv.net` or reproduce Windows GUI tests. AniSub reports maintenance/migration, PlanetDP is reported as a static archive, and Onsraman may return WordPress 403 even on the public RSS fallback.
- **Do first:** on a machine with internet, run `python scripts/trsub/backend/trsub.py selftest` then
  `python scripts/trsub/backend/trsub.py search "Ballerina.2025.1080p.BluRay.x264.AAC5.1-[YTS.MX].mp4" --json`.
  If `turkcealtyazi` or `planetdp` return 0 results, dump the raw HTML and fix the selectors in their `_parse_*` functions
  (assumptions documented in `RESEARCH.md` §3.1/3.2). Then test inside real mpv.net on Windows (`TASKS.md` §C).
- **Contracts you must keep:** provider module interface (`NAME, LABEL, search(http,q,cfg) -> [item]`, `download(http,item,cfg) -> (bytes, filename)`),
  item keys, backend JSON (see `PLAN.md` §3), output naming `<base>.tr.srt` / `<base>.tr.<label>.srt`, Lua 5.1 compatibility, stdlib-only Python.
- **Known gaps:** User-reported Windows checks have not been reproduced in the sandbox; provider availability varies by region and time. OneDrive direct download and RAR extraction remain unverified here (no 7z in sandbox); third-party maintenance, bot challenges, and API access cannot be guaranteed by code.
- **Language:** the user communicates in informal Turkish; docs and UI strings are Turkish. Keep UI strings Turkish.

## Türkçe özet

### Ne var?
- `MPV_ENV.md` → Gerçek Windows `mpv.net 7.1.2.0` + `libmpv 0.41` + `uosc v5.13.0` ortam belgesi ve değiştirilmemesi gereken kurallar.
- `scripts/trsub/` → TR altyazı eklentisi (Lua + Python).
- `scripts/uosc/`, `fonts/`, `scripts/*.lua`, `mpv.conf`, `input.conf`, `script-opts/uosc.conf` → Kullanıcının tam `mpv.net` arayüzü ve tüm eklentileri (tek tık kurulum + tutarlı geliştirme için).
- `script-opts/trsub.conf` → ayar şablonu (API anahtarları, DoH, proxy burada).
- `KURULUM.bat` + `install-windows.ps1` → tek tıkla tam kurulum yapan (veya `-OnlyTrsub` ile sadece eklentiyi güncelleyen) kurulum betikleri.
- `tests/` → `harness.py` + `test_network_setup.py` + `test_provider_fallbacks.py`.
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
1. İnternetli makinede `selftest` + gerçek aramalar (TASKS T-01…T-06). turkcealtyazi/planetdp seçicileri büyük ihtimalle ufak düzeltme ister.
2. Windows'ta gerçek mpv.net ile uçtan uca test (TASKS §C). Konsol penceresi titriyorsa `python_path=pythonw`.
3. Sonuçlara göre `auto_min_score` ve `PROVIDER_BONUS` ince ayarı; yanlış pozitif otomatik yükleme görülürse eşiği 55'e çek.

### Dokunurken dikkat
- `main.lua` **Lua 5.1 uyumlu** kalmalı (goto yok, `for` değişkenine atama yok, integer bölme yok).
- Python tarafında **pip paketi ekleme** (requests, bs4 vb. yok); 3.7 uyumluluğu (walrus yok, `list[str]` tip imleri yok).
- Sağlayıcı eklerken `providers/__init__.py` `ALL` listesine ekle ve `trsub.conf` açıklamasına yaz.
- Onsraman çevirileri yeniden dağıtılmaz; eklenti yalnızca yerel indirir.
- Kullanıcı mesajları/OSD Türkçe; loglar `~~home/trsub.log`.

### Oturum geçmişi (kısa)
1. Kullanıcı Ballerina (2025) BluRay için Türkçe altyazı istedi → Onsraman bulundu, linkler verildi.
2. Hangi sitelerden geldiği + ücretsiz Türkçe altyazı sitelerinin listesi verildi.
3. "mpv.net'te dosya açınca bütün siteleri otomatik tarayıp indiren eklenti yapabilir miyiz?" → bu proje.
4. Araştırma → mimari → backend → 8 sağlayıcı → Lua ön yüz → çevrimdışı testler → belgeler → zip.
