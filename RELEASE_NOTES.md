# mpv-trsub v1.1.5

## Türkçe

Resmî **AltyaziDB API** sağlayıcısı (`altyazidb_api`) ve **turkcealtyazi.org** için IMDb ile nokta atışı arama + `/filtre.php` yedek yolu. Ayrıca altyazının ait olduğu **video süresi** artık puanlamaya katılıyor — süre tutan altyazı üste çıkıyor.

### Bu sürümde

- **AltyaziDB resmî API (`altyazidb_api`)**: `https://altyazidb.com/api/v1` üzerinden `X-API-Key` ile arama ve indirme. Kayıt: altyazidb.com → üye ol → profil → API anahtarı → `trsub.conf: altyazidb_api_key=`. Anahtar yoksa sağlayıcı sessizce atlanır; mevcut anahtarsız `altyazidb` adaptörü eskisi gibi çalışmaya devam eder.
- Resmî API ile gelen ek bilgiler: `fps`, altyazının ait olduğu video **süresi**, `PAKET` sezon paketleri (`is_package`, `episode_range`), `ai_ceviri` (makine çevirisi → ceza), `forced`, `foreign_parts`, `hearing_impaired`, çevirmen/yükleyen ve `translator_note`.
- **Süre senkron sinyali**: mpv'nin bildirdiği `duration` ile altyazının süresi ±2 sn içinde eşleşirse sonuç güçlü biçimde öne alınır, 30 sn'den fazla sapmada ceza uygulanır. (Yalnız süre bilgisi veren sağlayıcılarda etkilidir.)
- **turkcealtyazi.org araması güçlendirildi**: ① IMDb ID ile doğrudan `find.php?cat=sub&find=tt…` (nokta atışı, ada/yıla takılmaz), ② başlık + yıl araması, ③ yeni `/filtre.php` gelişmiş arama yedeği (yıl ve film/dizi tipi filtreli). Yanlış içeriğe yönlenme koruması korunuyor.
- Ağ / API ayarları menüsüne "AltyaziDB resmî API anahtarı" satırı eklendi; hata satırından tek tıkla anahtar girişi. `v` kısayolu SubDL/OpenSubtitles için aynı kaldı.
- Varsayılan kaynak listesine `altyazidb_api` eklendi (anahtarsızsa atlanır, yani varsayılan davranış değişmez).
- Ağsız sözleşme testleri: yeni `tests/test_altyazidb_api_provider.py` (7 test) — anahtarsız atlama, IMDb/başlık araması, TR-dışı eleme, yanlış bölüm eleme, PAKET koruma, 401/429 mesajları, indirme başlığı.

### Doğrulama durumu

- Birim testleri: 45/45 geçti (`python3 -m unittest discover -s tests`), Lua harness: **TÜM TESTLER GEÇTİ**.
- Canlı API çağrısı bu ortamda yapılamadı (sandbox dışa TLS kapalı); AltyaziDB API sözleşmesi resmî dokümana (v1.7.0) göre uygulandı ve mock'landı. Gerçek anahtarla ilk denemede 401/429 mesajları yol gösterir.

### İndirilebilir dosyalar

- **`mpv-trsub-setup.exe`** — Tam Windows kurulum paketi.
- **`mpv-trsub.zip`** — Elle kurulum ve kaynak paketi.

## English

Official **AltyaziDB API** provider (`altyazidb_api`) and point-blank IMDb search plus a `/filtre.php` fallback for **turkcealtyazi.org**. Also, the **video duration** a subtitle belongs to now feeds the scoring — a subtitle whose runtime matches ranks higher.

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
