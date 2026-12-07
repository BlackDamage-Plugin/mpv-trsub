# trsub — Devir Teslim Notu (Handoff)

Bu klasörü devralan kişi/ajan için 5 dakikalık özet. Ayrıntılar: `PLAN.md` (mimari/kararlar), `TASKS.md` (yapılacaklar),
`RESEARCH.md` (site/API bulguları), `README.md` (kullanıcı belgesi).

## English brief (for an AI agent)

- **What:** mpv / mpv.net plugin that auto-searches Turkish subtitles across 8 sources when a file is opened, scores results against the
  file's release name/season/episode/fps, shows a per-site menu, downloads (zip/rar/7z aware), picks the right episode from season packs,
  writes `<video>.tr.srt` next to the video and loads it. Lua front-end (`scripts/trsub/main.lua`) + Python 3 stdlib back-end
  (`scripts/trsub/backend/`), one subprocess per provider, JSON over stdin/stdout.
- **State:** Phase 2 live validation completed (2026-12-07). Keyless Stremio-protocol providers added (`altyazidb`, keyless `opensubtitles` v3 via `opensubtitles-v3.strem.io`, Cinemeta + IMDb Suggest IMDb resolver in `core.py`, auto `.ass` detection) plus `anisub` (ready for OpenAnime migration). Live verified for movies (`Ballerina 2025`, `The Dark Knight`), TV series + season pack cache (`Severance S02E07`, `Breaking Bad S05E01→S05E02`), anime (`Sousou no Frieren E06`, `Solo Leveling S02E03`), `.zip`/`.7z` extraction, and installed into `%APPDATA%\mpv.net`.
- **Do first:** on a machine with internet, run `python scripts/trsub/backend/trsub.py selftest` then
  `python scripts/trsub/backend/trsub.py search "Ballerina.2025.1080p.BluRay.x264.AAC5.1-[YTS.MX].mp4" --json`.
  If `turkcealtyazi` or `planetdp` return 0 results, dump the raw HTML and fix the selectors in their `_parse_*` functions
  (assumptions documented in `RESEARCH.md` §3.1/3.2). Then test inside real mpv.net on Windows (`TASKS.md` §C).
- **Contracts you must keep:** provider module interface (`NAME, LABEL, search(http,q,cfg) -> [item]`, `download(http,item,cfg) -> (bytes, filename)`),
  item keys, backend JSON (see `PLAN.md` §3), output naming `<base>.tr.srt` / `<base>.tr.<label>.srt`, Lua 5.1 compatibility, stdlib-only Python.
- **Known gaps:** OneDrive direct download untested; RAR extraction untested (no 7z in sandbox); anisub.co offline (provider not written);
  turkcealtyazi/planetdp HTML structure assumed from reference repos.
- **Language:** the user communicates in informal Turkish; docs and UI strings are Turkish. Keep UI strings Turkish.

## Türkçe özet

### Ne var?
- `scripts/trsub/` → mpv.net'in `scripts/` klasörüne kopyalanacak paket (Lua + Python).
- `script-opts/trsub.conf` → ayar şablonu (API anahtarları burada).
- `install-windows.ps1` → kopyalayan + Python/7-Zip kontrol eden betik.
- `tests/harness.py` → mpv olmadan tüm akışı çalıştıran test (`pip install lupa` gerekir).
- `mpv-trsub.zip` → yukarıdakilerin paketlenmiş hali (kullanıcıya verilen).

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
