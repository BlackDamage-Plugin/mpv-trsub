# mpv-trsub v1.2.4

## Türkçe

**Arayüz kilitlenmesi düzeltildi.** v1.2.3'te menünün tıklanamaması, ekranın donması ve altyazı menüsünün bir daha açılmaması, iki menünün üst üste çizilmesinden kaynaklanıyordu.

### Kök neden

trsub, uosc'nin kurulu olup olmadığını yalnızca `script-opts` klasörünün yanındaki `scripts/uosc` klasörüne bakarak anlıyordu. Bu kontrol `mp.utils.file_info` fonksiyonuna bağlıydı ve **portatif kurulumda / farklı `--config-dir` ile başlatıldığında** yanlış sonuç veriyordu. Sonuç: trsub "uosc yok" sanıp **kendi sahte menüsünü** çiziyor, uosc de **gerçek menüsünü** çiziyordu.

İki menü üst üste bindiğinde:
- tıklamalar alttaki sahte menüye gidiyor → "hiçbir butona tıklanmıyor",
- uosc'nin fare bölgeleri trsub'ın zorunlu tuş bağlamalarıyla çakışıyor → **arayüz donuyor**,
- donma sonrası menü bir daha açılmıyor, arama çubuğu ve çeviri sayfasındaki butonlar ölü kalıyordu.

### Düzeltmeler

- **uosc algılama iki katmanlı**: hem `scripts/uosc` klasörü, hem trsub'ın **kendi yanındaki** `uosc/main.lua` kontrol ediliyor; ayrıca uosc'nin her başlangıçta yayınladığı `uosc-version` mesajı dinleniyor. Mesaj sonradan gelirse trsub kendi çizimini bırakıp menüyü uosc'ye devrediyor.
- **Menü açıkken sağ tık artık hiçbir şey yapmıyor.** Eski davranış `close_menu()` + `open_tools()` çağırıyordu; uosc'nin menü kapanma animasyonu sürerken bu, iki overlay ve zorunlu tuş bağlaması çakışması yaratıp arayüzü kilitliyordu. Araç şeridi menüden açılır: **Diğer işlemler → Altyazı araçları**.
- **Çift menü testi eklendi**: uosc varken trsub'ın kendi menüsünü **çizmediği** ve **hiç zorunlu tuş bağlamadığı** otomatik doğrulanıyor. Düzeltme geri alınınca testin gerçekten patladığı kontrol edildi.

> **Önemli — eski kurulum**: Ekran görüntüsünde satır başına **7 ikon** görünüyorsa (📁 ▶ ◀ ▶▶ ◀◀ ↺ 🗑) bu **v1.2.2** arayüzüdür; v1.2.3+ satır başına **tek ⚙ ikon** kullanır. Kurulumu güncelleyin.

### Doğrulama

- 64 birim testi geçti; Lua harness'ı geçti (uosc'li ve uosc'siz iki senaryo).
- **Doğrulanamadı**: gerçek mpv + uosc penceresinde elle tıklama (bu ortamda GUI yok). Çift menü senaryosu sentetik mpv API'siyle birebir canlandırıldı.

## English

**UI freeze fixed.** In v1.2.3 the unclickable menu, the frozen screen and the subtitle menu never reopening were caused by two menus being drawn on top of each other.

### Root cause

trsub detected uosc only by checking for a `scripts/uosc` folder next to `script-opts`. That check depended on `mp.utils.file_info` and gave the wrong answer in **portable installs / with a different `--config-dir`**. Result: trsub believed uosc was absent and drew its **own fake menu**, while uosc drew its **real menu**.

With both menus overlapping:
- clicks landed on the fake menu underneath → "nothing is clickable",
- uosc's pointer zones collided with trsub's forced key bindings → **the UI froze**,
- after the freeze the menu never reopened and the search bar and translation-page buttons stayed dead.

### Fixes

- **Two-layer uosc detection**: checks the `scripts/uosc` folder *and* the `uosc/main.lua` next to trsub itself, and listens for the `uosc-version` message uosc publishes on every start. If the message arrives later, trsub drops its own drawing and hands the menu to uosc.
- **Right click no longer does anything while the menu is open.** The old behaviour called `close_menu()` + `open_tools()`; while uosc's menu close animation was running this collided two overlays with forced key bindings and froze the UI. Open the tool strip from the menu instead: **Other actions → Subtitle tools**.
- **Double-menu test added**: with uosc present, trsub must not draw its own menu and must not bind any forced keys. Verified that the test actually fails when the fix is reverted.

> **Important — old install**: if your rows show **7 icons** (📁 ▶ ◀ ▶▶ ◀◀ ↺ 🗑) that is the **v1.2.2** UI; v1.2.3+ uses a single ⚙ icon per row. Please update.

### Verification

- 64 unit tests pass; the Lua harness passes (both the uosc-present and uosc-absent scenarios).
- **Not verified**: hand-clicking in a real mpv + uosc window (no GUI here). The double-menu scenario was replayed one-to-one through the synthetic mpv API.

<details>
<summary>Önceki sürümler / Previous releases (v1.2.3 ve öncesi)</summary>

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
