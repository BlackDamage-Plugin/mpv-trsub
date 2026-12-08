# mpv-trsub v1.4.0 — Sade menü, kara liste, arama paleti ve tam denetim

## 🇹🇷 Türkçe

### Bu sürümün özeti
Arayüz baştan tasarlandı: ana menü **30+ satırdan 8 satıra** indi, hiçbir özellik kaybolmadı.
Ayrıca 12 gerçek hata bulunup düzeltildi — ikisi tamamen ölü menüydü.

### 1) Yeni, sade ana menü (8 satır)
```
⚡ En iyi eşleşme      → Enter: indir · ⋯: uyum ayrıntısı / sıradaki sonucu dene / sayfayı aç / kara listeye al
🔍 Film / dizi ara…
📄 Sonuçlar (N)        → kaynak kaynak gruplu; sonda Kaynak durumu + Kara liste yönetimi
⏱ Eşitleme durumu
⚙ Ayarlar ve araçlar
🛠 Diğer işlemler
🌐 Ağ / API ayarları
📁 İndirilenler (N)
```

- **Sonuçlar alt menüsü:** `AltyaziDB (9) · en iyi 92p → satırlar`. Kaynak başlıkları artık sonuçlarla iç içe değil; menü açılışta taşmıyor.
- **Birleşik kart:** "Sıradaki sonucu dene" ayrı satır değil, en iyi eşleşme kartının eylemi (4 iş tek satırda).
- **Kaynak durumu** ve **Kara liste** yönetimi `Sonuçlar` içine taşındı — ana ekranda yer kaplamıyor.
- **Arama paleti:** menü açıkken yazmaya başla; **tüm alt menülerde** filtreler. `yts` yaz → sadece o sürümün satırları kalır.
- Sonuç yoksa başlık "Sonuçlar (0)" değil, doğru şekilde **"Kaynaklar"**.

### 2) Yeni yetenekler
- **Kara liste (Bazarr mantığı):** bir sonucun `⋯` menüsünden *"Bu altyazıyı kara listeye al"*. Bozuk/senkronsuz altyazı bir daha önerilmez. `Sonuçlar → Kara liste (N)` altında her girdi **kaynak + dosya adıyla** listelenir, tek tek geri alınabilir. Kayıt: `~~/trsub_extras.json`.
- **HI filtresi:** "MT gizle"nin kardeşi. Açıkken HI (işitme engelli) etiketli altyazılar listeden düşer, "en iyi eşleşme" de HI olmayana kayar. Menüden anlık aç/kapa (`hide_hi` ile kalıcı).
- **Otomatik yükseltme** (`auto_upgrade`, varsayılan kapalı): aynı film için daha önce indirilenden **belirgin daha iyi** sonuç çıkarsa indirir (dosya başına bir kez). Mevcut dosya silinmez, yeni adla yazılır. Puan hafızası `trsub_extras.json → scores` içinde tutulur.
- **Eşik altı otomatik eşitleme** (`auto_sync_below`, varsayılan 0 = kapalı): puanı eşiğin altındaki altyazı indirilir indirilmez LAPSE/alass ile eşitlenir.
- **Kararlı satır kimlikleri:** menü yenilendiğinde anahtarlar kaymaz; tıklanan satır **her zaman aynı altyazıyı** indirir (yerel altyazılar ve kara liste dahil).
- **Sessiz tıklama yok:** geçersizleşmiş bir satıra tıklanırsa sessiz kalmaz, uyarı gösterir.

### 3) Düzeltilen gerçek hatalar
| Hata | Etki |
|---|---|
| `Alt+G` **Görüntü profili** menüsünde `callback` yoktu | Menü açılıyor ama **hiçbir satır tıklamaya cevap vermiyordu** (uosc kuralı). Düzeltildi. |
| `Alt+H` **İzleme geçmişi / favoriler** menüsünde de `callback` yoktu | "Kaldığın yerden devam", favori ekle/çıkar, geçmişten aç — hepsi ölüydü. Düzeltildi. |
| Geçmiş menüsü `S.pane`'i değiştiriyordu | Sonradan açılan ana menü yanlış panelde açılıyordu |
| Kaydırma (0,5 sn) sonrası iz yeniden eklenmiyordu | İz listesi tazelenmemişse altyazı ekranda kaybolabiliyordu; ekleme artık garantili |
| Otomatik eşitleme 1,5 sn gecikmeliydi | Bu arada video değişirse yanlış dosyanın altyazısı eşitlenirdi; artık nesil (`gen`) kontrolü var |
| Arşivlerde boyut sınırı yoktu | Şişirilmiş zip (zip bomb) belleği tüketebiliyordu; üye 60 MB / toplam 200 MB sınırı |
| Puan hafızası sınırsız büyüyordu | 300 dosyada sıfırlanıyor |

### 4) Doğrulama
**169 test — 167 geçti, 2 atlandı** (ikisi gerçek internet isteyen `TRSUB_ONLINE=1` testi) + `tests/harness.py` uçtan uca yeşil (31 alt çubuk kontrolü, çift menü yok, tuş sızıntısı yok).

Bu sürümde **ilk kez "mutlu yol" uçtan uca test edildi** (gerçek backend + gerçek dosya):
arama → indirme → `<video>.tr.srt` olarak videonun yanına yazma → mpv'ye `sub-add … select … tr` → başarı bildirimi → puan kaydı → menüde *İndirilenler (1)* satırı.
Üzerine yazmama koruması, otomatik yükseltme ve eşik altı eşitleme de gerçek akışta doğrulandı.
Tam denetim raporu: `AUDIT.md` (12 bulgu, yöntem ve doğrulanamayanlar listesi).

### İndirilebilir dosyalar
- **`mpv-trsub-setup-1.4.0.exe`** — Windows x64 tam paket kurulum (trsub + uosc 5.13.0 + dahili LAPSE ve alass/FFmpeg). Üzerine kur; `trsub.conf` korunur.
- **`mpv-trsub-1.4.0.zip`** — taşınabilir tam paket (kaynak + kurulum dosyaları).
- **`mpv-trsub.zip`** — eski bağlantılar kırılmasın diye tutulan sürümsüz kopya.

> Not: Bu sürümde arayüz dili Türkçe kaldı. Yeni ayarlar `script-opts/trsub.conf` içinde yorumlu olarak duruyor (`auto_upgrade`, `auto_upgrade_margin`, `auto_sync_below`, `hide_hi`). Varsayılanlar güvenli: otomatik yükseltme ve eşik altı eşitleme **kapalı**.

---

## 🇬🇧 English

### Summary
The UI was redesigned from scratch: the main menu went from **30+ rows to 8**, with no feature removed.
12 real bugs were found and fixed — two of them were entirely dead menus.

### 1) New, compact main menu (8 rows)
- **Best match** card: Enter downloads; the `⋯` menu holds *match details / try next / open page / blacklist* (4 actions, one row).
- **Search movie / series…**
- **Results (N)**: grouped per provider, ending with **Source status** and **Blacklist** management.
- **Sync status · Settings & tools · Other actions · Network / API settings · Downloads (N)**.
- **Search palette:** just start typing; it filters **inside all submenus** (`yts` → only that release).
- Empty search now shows **"Sources"** instead of a misleading "Results (0)".

### 2) New capabilities
- **Blacklist** (Bazarr-style): blacklist a bad result from its `⋯` menu; it is never suggested again. Manage entries one by one under `Results → Blacklist (N)` (stored in `~~/trsub_extras.json`).
- **HI filter**: hides hearing-impaired results and shifts "best match" to a clean candidate; toggle in the menu, persist with `hide_hi`.
- **Auto-upgrade** (`auto_upgrade`, off by default): when a *clearly better* candidate appears for the same file, it is downloaded once. Existing files are never overwritten (new name), scores are remembered per file.
- **Auto-sync below threshold** (`auto_sync_below`, default 0 = off): if the downloaded subtitle's score is below the threshold, it is synced right after download.
- **Stable row identities**: keys no longer shift when the list refreshes (local subtitles and blacklist included), so a click always acts on the same item. Stale clicks now warn instead of doing nothing.

### 3) Real bugs fixed
- **`Alt+G` Image profile menu and `Alt+H` History/favorites menu had no `callback`** — uosc never delivers clicks for such menus, so every row was dead. Fixed; a regression test now guards *every* uosc menu.
- History menu mutated `S.pane`, leaving the main menu on the wrong panel.
- After a 0.5 s shift the subtitle track could disappear (re-add is now guaranteed).
- Auto-sync could target the wrong file if playback changed during its delay (generation guard).
- Archive extraction had no size limits (zip-bomb guard: 60 MB per entry / 200 MB total).
- Score memory now resets past 300 files.

### 4) Verification
**169 tests — 167 passed, 2 skipped** (the two need real network: `TRSUB_ONLINE=1`), plus the end-to-end `tests/harness.py`.
The happy path is tested end-to-end for the first time: search → download → write `<video>.tr.srt` next to the video → `sub-add … select … tr` → success notice → score saved → *Downloads (1)* row in the menu. Overwrite protection, auto-upgrade and auto-sync are covered by real-flow tests. Full audit: `AUDIT.md`.

### Downloads
- **`mpv-trsub-setup-1.4.0.exe`** — Windows x64 full installer (trsub + uosc 5.13.0 + bundled LAPSE and alass/FFmpeg; keeps your `trsub.conf`).
- **`mpv-trsub-1.4.0.zip`** — portable full package.
- **`mpv-trsub.zip`** — unversioned copy kept for old links.

Defaults are safe: auto-upgrade and auto-sync are **off** unless you enable them in `script-opts/trsub.conf`.
