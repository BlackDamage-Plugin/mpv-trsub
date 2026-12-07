# mpv-trsub v1.2.3

## Türkçe

Menü satırlarındaki 7 küçük ikon **tek ikona** indirildi; yedi ayrı eylem artık fare imlecinin **hemen üstünde** açılan bir **araç şeridinde** toplanıyor. Alt menü yok — şerit yukarı doğru, imlecin üstünde açılır.

### Bu sürümde — araç şeridi

- **Tek ikon, tek şerit**: her altyazı satırında artık yalnızca bir `⚙` (tune) ikonu var. Tıklayınca 9 butonlu şerit açılır: **↻** otomatik eşitle · **↺** eşitlemeyi geri al · **◀** 0,5 sn geri · **▶** 0,5 sn ileri · **◀◀** 5 sn geri · **▶▶** 5 sn ileri · **🕐** yedeğe dön · **📁** klasörü aç · **🗑** sil.
- **İmlecin üstünde açılır**: şeridin alt kenarı imlecin 14 px üstünde konumlanır; ekranın üstüne çarpınca aşağı kaymaz, üst kenarda kalır. Açılış anındaki fare y'sine **sabitlenir** — böylece fare butona binebilir (canlı takip etseydi imleç şeridin içine giremez, hover/tıklama hiç tutmazdı).
- **Hover + etiket**: farenin üstündeki buton yeşil (`#70EE80`) vurgulanır ve adı şeridin hemen üstünde yazılır. Etiket arka planla çakışmaz.
- **İkonlar font/emoji değil**: hepsi ASS vektör poligonlarıyla çizilir (`\p1`), yani hiçbir sistemde eksik glif/kutu görünmez. Beşinci buton ◀◀ (5 sn geri), altıncı ▶▶ (5 sn ileri) olarak düzeltildi — ilk yazımda iki ok da ters yöndeydi.
- **Klavye**: şerit açıkken `1`–`9` sıradaki aracı çalıştırır, `e` otomatik eşitler; **sağ tık** veya `Esc` kapatır. Sol tık butona denk gelirse çalıştırır, boşluğa denk gelirse şeridi kapatır.
- **Menü**: "Diğer işlemler" altındaki 4 kaydırma/eşitleme satırı tek bir **"Altyazı araçları"** satırına indirildi. Altyazı satırında **sağ tık** da şeridi açar.

### Düzeltmeler

- İkon koordinatları `\pos` ile çift ofsetleniyordu (ikonlar ekran dışına çiziliyordu) — merkeze göre yerel koordinata çevrildi.
- Şerit arka planı tek poligona indirildi (`\p1` sayısı sabit), `%.1f` ondalık noktası renk etiketlerine sızmayacak şekilde ayrıldı.

### Doğrulama

- 64 birim testi geçti (`python3 -m unittest discover -s tests`).
- Lua harness yeniden yazıldı: satırların **tam olarak bir** `sub_tools` ikonu taşıdığı, artık `resync_*` / `open_folder` / `delete_sub` / `restore_backup` satırı **kalmadığı** doğrulanıyor; şerit render'ı ASS olarak incelenip imleç y=700 iken şeridin `y < 700` olduğu ve tıklama bağının kurulduğu kontrol ediliyor.
- **Doğrulanamayan**: gerçek mpv/uosc penceresinde fare ile elle tıklama (bu ortamda GUI yok). Şerit geometrisi ve ASS çıktısı sentetik mpv API'siyle üretilip piksel olarak render edilerek gözle kontrol edildi.

## English

The 7 tiny icons on each menu row are collapsed into **one** icon; the seven actions now live in a **toolbar that opens immediately above the mouse pointer**. There is no submenu — the strip opens upward, above the cursor.

### In this release — the tool strip

- **One icon, one strip**: every subtitle row now carries a single `⚙` (tune) icon. Clicking it opens a 9-button strip: **↻** auto sync · **↺** undo sync · **◀** 0.5 s back · **▶** 0.5 s forward · **◀◀** 5 s back · **▶▶** 5 s forward · **🕐** restore backup · **📁** open folder · **🗑** delete.
- **Opens above the pointer**: the strip's bottom edge sits 14 px above the cursor. If that would push it past the top edge it stays at the top instead of flipping downward. It is **pinned** to the mouse Y captured at open time — with live following the cursor could never reach a button, so hover and clicks would never register.
- **Hover + label**: the button under the cursor highlights green (`#70EE80`) and its name is drawn just above the strip, clear of the background.
- **Icons are vector, not font/emoji**: every glyph is drawn as an ASS polygon (`\p1`), so no system can render them as missing-glyph boxes. Buttons 5 and 6 are ◀◀ (5 s back) and ▶▶ (5 s forward); the first draft had those two arrows pointing the wrong way.
- **Keyboard**: with the strip open, `1`–`9` fire the corresponding tool and `e` runs auto-sync; **right click** or `Esc` closes it. Left click on a button fires it, on empty space closes the strip.
- **Menu**: the four resync/sync rows under "Other actions" are replaced by one **"Subtitle tools"** row. **Right click** on a subtitle row opens the strip as well.

### Fixes

- Icon coordinates were double-offset by `\pos` (glyphs were drawn off-screen); they are now relative to the glyph centre.
- The strip background is a single polygon, and `%.1f` decimal dots are kept out of the colour tags.

### Verification

- 64 unit tests pass (`python3 -m unittest discover -s tests`).
- The Lua harness was rewritten: rows must carry **exactly one** `sub_tools` icon with no `resync_*` / `open_folder` / `delete_sub` / `restore_backup` rows left; the strip's ASS render is inspected to assert `y < 700` for a cursor at y=700 and that the click binding exists.
- **Not verified**: hand-clicking with a real mouse in an actual mpv/uosc window (no GUI in this environment). Geometry and ASS output were generated through a synthetic mpv API and rendered to pixels for visual inspection.

<details>
<summary>Önceki sürümler / Previous releases (v1.2.2 ve öncesi)</summary>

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
