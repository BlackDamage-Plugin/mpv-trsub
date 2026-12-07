# mpv-trsub v1.2.5

## Türkçe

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

## English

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
