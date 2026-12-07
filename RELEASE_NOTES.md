# mpv-trsub v1.1.6

## Türkçe

**Elle kontrol edilebilen mekanikler** bu sürümün ana konusu: altyazı kaydırma (senkron düzeltme) + geri alma, videoya **gömülü Türkçe altyazıyı çıkarma** (ffmpeg, internet gerekmez), altyazı **klasörünü açma**, sıradaki sonucu deneme, makine çevirisi filtresi. Buna ek olarak resmî **AltyaziDB API** sağlayıcısı ve turkcealtyazi için IMDb ile nokta atışı arama geldi.

### Bu sürümde — altyazı mekanikleri

- **Altyazı kaydırma (senkron düzelt)**: `[` / `]` ile 0.5 sn, `{` / `}` ile 5 sn. SRT/VTT/ASS/SSA hepsi desteklenir (ASS'te yalnız `Dialogue:` satırları değişir). İlk kaydırmada `<dosya>.bak` yedeği oluşur, sonraki kaydırmalarda ezilmez. Menüde 4 yönlü eylem olarak da var.
- **Kaydırmayı geri al**: `b` tuşu veya menüdeki “Kaydırmayı geri al (.bak)”. `.bak` yoksa anlaşılır hata verir.
- **Gömülü Türkçe altyazıyı çıkar**: `e` tuşu / menü. `ffmpeg -map 0:s:m:language:tur -c:s srt` ile MKV/MP4 içindeki TR izi `<video>.tr.gomulu.srt` olarak yazılır ve anında yüklenir. **İnternet gerekmez.** ffmpeg yoksa sessizce devre dışı kalır; `trsub.conf: ffmpeg_path=` ile yol verilebilir, aksi hâlde PATH ve mpv klasörü taranır.
- **Gömülü altyazı farkındalığı**: dosya açıldığında `ffprobe` ile TR izi kontrol edilir (`probe_embedded_subs`), varsa menüde bildirilir.
- **Altyazı klasörünü aç**: `O` tuşu / menü satırı / her altyazı satırının eylem ikonu. Windows'ta `explorer`, macOS `open`, Linux `xdg-open` (önceki sürümde Windows'ta `mpv run` yolu kırıktı, düzeltildi).
- **Sıradaki sonucu dene**: `n` tuşu veya menü. Otomatik indirme başarısız olursa otomatik olarak **bir sonraki** en iyi sonuca geçer; tükenirse durur.
- **Tekrar yüklemeyi engelleme**: aynı dosya zaten yüklüyse `sub-add` ile ikinci kopya açılmaz, mevcut iz seçilir.
- **Makine çevirisi filtresi**: menüden tek tıkla MT sonuçları gizlenir/gösterilir (`machine_translations` ayarına dokunmadan).
- **Log erişimi**: menüden `trsub.log` açılır; dosya 2 MB'ı geçince otomatik `trsub.log.1`'e döndürülür.

### Bu sürümde — kaynaklar

- **Resmî AltyaziDB API (`altyazidb_api`)**: `https://altyazidb.com/api/v1` + `X-API-Key`. Kayıt: altyazidb.com → üye ol → profil → API anahtarı → `trsub.conf: altyazidb_api_key=`. Anahtar yoksa sağlayıcı sessizce atlanır; anahtarsız `altyazidb` adaptörü eskisi gibi çalışır.
- Resmî API ek bilgileri: `fps`, altyazının ait olduğu **video süresi**, `PAKET` sezon paketleri (`episode_range`), `ai_ceviri`, `forced`, `foreign_parts`, `hearing_impaired`, çevirmen/yükleyen, `translator_note`.
- **Süre senkron sinyali**: mpv'nin `duration` bilgisi ile altyazının süresi ±2 sn içinde eşleşirse güçlü puan artışı, 30 sn'den fazla sapmada ceza.
- **turkcealtyazi.org araması 3 kademeli**: ① IMDb ID ile nokta atışı (`find.php?cat=sub&find=tt…`), ② başlık + yıl, ③ `/filtre.php` gelişmiş arama yedeği.

### Doğrulama durumu

- **57 birim testi** geçti (12'si yeni `tests/test_local_mechanics.py`: SRT/VTT/ASS kaydırma, tek yedek, sıfırda kırpma, yedekten geri alma, sahte ffmpeg/ffprobe ile uçtan uca çıkarma ve iz ayrıştırma).
- Lua harness (mpv taklidi, menü + arama + indirme akışı): **TÜM TESTLER GEÇTİ**; yeni menü satırları ve eylemleri de doğrulanıyor.
- Gerçek ffmpeg indirilemedi (bu ortamda release asset'lerine TLS kapalı); kod yolu sahte ffmpeg/ffprobe ile test edildi. Canlı AltyaziDB API çağrısı da yapılamadı; sözleşme resmî dokümana (v1.7.0) göre uygulandı.

### İndirilebilir dosyalar

- **`mpv-trsub-setup.exe`** — Tam Windows kurulum paketi.
- **`mpv-trsub.zip`** — Elle kurulum ve kaynak paketi.

## English

**Manual mechanics** are the focus of this release: subtitle shifting (sync fix) with undo, extracting **embedded Turkish subtitles** from the video (ffmpeg, no network needed), opening the subtitle folder, trying the next result, and a machine-translation filter. On the sources side: an official **AltyaziDB API** provider and point-blank IMDb lookup for turkcealtyazi.

### Subtitle mechanics

- **Shift subtitles (sync fix)**: `[` / `]` for 0.5 s, `{` / `}` for 5 s. SRT/VTT/ASS/SSA all supported (ASS touches only `Dialogue:` lines). The first shift creates `<file>.bak`, later shifts never overwrite it.
- **Undo the shift**: `b` or the “Kaydırmayı geri al (.bak)” menu action; explains itself when no backup exists.
- **Extract embedded Turkish subtitles**: `e` / menu. Runs `ffmpeg -map 0:s:m:language:tur -c:s srt` and writes `<video>.tr.gomulu.srt`, then loads it. **No network.** Silently disabled when ffmpeg is absent; `trsub.conf: ffmpeg_path=` pins the path, otherwise PATH and the mpv folder are searched.
- **Embedded-subtitle awareness**: on file load `ffprobe` checks for a Turkish track and the menu reports it.
- **Open subtitle folder**: `O` / menu / per-row action icon. Windows uses `explorer`, macOS `open`, Linux `xdg-open` (the previous Windows path via `mpv run` was broken and is fixed).
- **Try the next result**: `n` / menu. If an automatic download fails, the next best result is tried automatically and the chain stops when exhausted.
- **No duplicate loads**: an already-loaded file is selected instead of added twice.
- **Machine-translation filter**: one toggle hides/shows MT results without touching `machine_translations`.
- **Log access**: the menu opens `trsub.log`; the file rotates to `trsub.log.1` past 2 MB.

### Sources

- **Official AltyaziDB API (`altyazidb_api`)**: `https://altyazidb.com/api/v1` with `X-API-Key`. Register: altyazidb.com → sign up → profile → API key → `trsub.conf: altyazidb_api_key=`. Without a key the provider is silently skipped; the keyless `altyazidb` adapter keeps working.
- Extra fields: `fps`, the release **duration**, `PAKET` season packs (`episode_range`), `ai_ceviri`, `forced`, `foreign_parts`, `hearing_impaired`, translator/uploader, `translator_note`.
- **Duration signal**: matching mpv's `duration` within ±2 s is strongly rewarded; drift over 30 s is penalised.
- **turkcealtyazi.org in three stages**: ① direct IMDb lookup (`find.php?cat=sub&find=tt…`), ② title + year, ③ `/filtre.php` advanced-search fallback.

### Verification

- **57 unit tests** pass (12 new in `tests/test_local_mechanics.py`: SRT/VTT/ASS shifting, single backup, clamping at zero, restore, end-to-end extraction and track parsing with fake ffmpeg/ffprobe).
- Lua harness (fake mpv, menu + search + download flow): **all tests passed**, including the new menu rows and actions.
- Real ffmpeg could not be downloaded here (release assets are TLS-blocked in this sandbox); the code path was exercised with fake binaries. Live AltyaziDB API calls were not possible either; the contract follows the official v1.7.0 docs.

### What's new

- **Official AltyaziDB API (`altyazidb_api`)**: search and download over `https://altyazidb.com/api/v1` with `X-API-Key`. Sign-up: altyazidb.com → register → profile → API key → `trsub.conf: altyazidb_api_key=`. Without a key the provider is silently skipped, so the existing keyless `altyazidb` adapter keeps working exactly as before.
- Extra fields from the official API: `fps`, the **duration** of the release the subtitle was made for, `PAKET` season packs (`is_package`, `episode_range`), `ai_ceviri` (machine translation → score penalty), `forced`, `foreign_parts`, `hearing_impaired`, translator/uploader and `translator_note`.
- **Duration matching signal**: when mpv's `duration` and the subtitle's runtime agree within ±2 s the result is strongly boosted; drift over 30 s is penalised. Only affects providers that report durations.
- **turkcealtyazi.org search hardened**: ① direct IMDb lookup (`find.php?cat=sub&find=tt…`), ② title + year search, ③ new `/filtre.php` advanced search fallback (year and movie/series type filters). The wrong-title redirect guard is preserved.
- "AltyaziDB official API key" row added to the Network / API settings menu, with one-click key entry from the error row.
- `altyazidb_api` added to the default provider list (skipped when no key is set, so default behaviour is unchanged).
- Offline contract tests: new `tests/test_altyazidb_api_provider.py` (7 tests) covering keyless skip, IMDb/title search, non-Turkish filtering, wrong-episode filtering, season-pack retention, 401/429 messages and the download header.

### Verification

- Unit tests: 45/45 passing (`python3 -m unittest discover -s tests`); Lua harness: **all tests passed**.
- A live API call could not be made from the build sandbox (outbound TLS is closed). The AltyaziDB contract was implemented against the official v1.7.0 docs and mocked; on a real key, 401/429 messages point at the fix.

### Downloads

- **`mpv-trsub-setup.exe`** — full Windows installer.
- **`mpv-trsub.zip`** — manual-install/source package.

---

## Önceki sürümler / Previous releases

<details>
<summary>v1.1.4 — TSDB, SubF2M, TVsubtitles.net, AnimeKalesi</summary>

# mpv-trsub v1.1.4

## Türkçe

Film, dizi ve IMDb eşleşmesi bulunan animeler için anahtarsız The Subtitle DB (TSDB) API sağlayıcısı; ayrıca anahtarsız SubF2M, TVsubtitles.net ve AnimeKalesi scraper'ları eklendi. SubF2M film/dizi, TVsubtitles dizi/bölüm, AnimeKalesi anime altyazılarına yöneliktir. `PROVIDER_RESEARCH.md` kanıt seviyelerini ve kaynak/limit değerlendirmesini içerir; üç yeni HTML kaynağının canlı indirme akışı henüz her biri için doğrulanmış değildir.

### Bu sürümde

- Varsayılan kaynak listesine TSDB, SubF2M, TVsubtitles.net ve AnimeKalesi eklendi; kişisel API key gerekmez (SubDL/SubSource gibi mevcut key'li opsiyonlar dışında). Arama hataları diğer sağlayıcıları durdurmaz.
- SubF2M film/dizi, TVsubtitles.net dizi bölümü, AnimeKalesi yalnız anime altyazılarını tarar; HTML/bot koruması nedeniyle canlı indirme her kaynakta garanti değildir.
- Film ve bölüm araması IMDb kimliğiyle yapılır; kimlik çözülemezse tür ve bölüm bilgili başlık aramasına düşer.
- AI ile üretilmiş altyazılar sonuçtan çıkarılır; sağlayıcı HTTP 404'ü boş sonuç, 429/503'ü hata olarak doğru ayırır.
- Türkçe altyazı ve indirme uç noktaları canlı örneklerle kontrol edildi. Tam katalog veya altyazı senkron/çeviri kalitesi garanti edilmez.
- README ve `PROVIDER_RESEARCH.md` içinde TSDB'nin istediği atıf/bağlı olmama bildirimi yer alır.
- Windows CI: Python testleri, Lua harness, PowerShell kurulum yükseltme, ZIP doğrulaması ve NSIS EXE kurulum/kaldırma smoke testleri.

### Kaynak kullanım notu

Kimlik tabanlı TSDB lookup uçları anahtarsızdır; başlık arama/indirme kullanım limitleri vardır. Arama, yalnız oynatılan içerik için tetiklenir; toplu katalog indirme yapılmaz. EXE içine kişisel API anahtarı veya servis hesabı gömülmez.

### İndirilebilir dosyalar

- **`mpv-trsub-setup.exe`** — Tam Windows kurulum paketi.
- **`mpv-trsub.zip`** — Elle kurulum ve kaynak paketi.

---

## English

Added the keyless The Subtitle DB (TSDB) API provider plus keyless SubF2M, TVsubtitles.net, and AnimeKalesi scrapers. SubF2M covers movies/TV, TVsubtitles.net covers TV episodes, and AnimeKalesi covers anime subtitles only. `PROVIDER_RESEARCH.md` records evidence levels and reliability; live download flows are not yet confirmed for every new HTML source.

### What's new

- Added TSDB, SubF2M, TVsubtitles.net, and AnimeKalesi to the default source list; these do not require personal API keys. Existing optional key-based providers remain optional.
- SubF2M covers movies/TV, TVsubtitles.net covers TV episodes, and AnimeKalesi searches anime subtitles only. HTML/bot protections mean live downloads are not guaranteed for every source.
- Searches movies and episodes by IMDb ID, with a type/episode-aware title fallback when an ID cannot be resolved.
- Excludes AI-generated subtitle rows and distinguishes an HTTP 404 (no result) from 429/503 service errors.
- Live Turkish lookup and download examples were checked. This does not guarantee coverage, subtitle sync, translation quality, or uninterrupted service.
- Added TSDB's required attribution/non-endorsement notice to the README and `PROVIDER_RESEARCH.md`.
- Windows CI runs Python tests, the Lua harness, PowerShell install/upgrade checks, ZIP verification, and NSIS EXE install/uninstall smoke tests.

### Source usage note

ID-based TSDB lookups do not need a key; title search and downloads have usage limits. Searches run for the currently played media, not as bulk catalogue downloads. No personal API key or service account is embedded in the EXE.

### Downloads

- **`mpv-trsub-setup.exe`** — Full Windows installer.
- **`mpv-trsub.zip`** — Manual-install/source package.

</details>
