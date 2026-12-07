# mpv-trsub v1.2.11 — her satır çalışıyor: eşitleme durumu, görüntü/altyazı profilleri, gece sesi, iki altyazı, intro atlama, sonraki bölüm, geçmiş+favoriler

> ⚠️ **Not:** Windows'ta uosc ile tam doğrulama yapıldı; LAPSE/alass ikili dosyaları depoda olmadığı için eşitleme motoru bu ortamda çalıştırılamadı — panel bu durumda da dürüst bir hata satırı gösterir (donma yok).

## 🇹🇷 Türkçe

### Yeni: "Diğer işlemler" altında çalışan araç satırları

Artık her şey tek menüde ve **her satır tıklanınca gerçekten bir şey yapıyor**. Mevcut hiçbir düğme kaldırılmadı.

- **Eşitleme durumu** — Eşitleme artık kara kutu değil. Panel seçili ses izini, aşamayı, geçen süreyi, kullanılan motoru (LAPSE/alass/ffsubsync), yapılan kaydırmayı (+,− saniye) ve satır sayısını gösteriyor. Denenen her motor ✓/✗ olarak listeleniyor. Menü açıkken sayaç saniye saniye işler; **İptal** ve **Geri al** eylemleri aynı yerden erişilebilir.
- **Görüntü profili** — Orijinal / Sığdır / Doldur / Uzat. Eski "uzat / kırp / otomatik kırp" düğmeleri aynen duruyor; bu satır onların üstüne anlaşılır bir seçim koyuyor.
- **Altyazı görünümü** — Yazı boyutu, dikey konum, kenarlık kalınlığı (+/− ile), beyaz/sarı renk, ve **ASS stillerini koru** anahtarı (animelerde gömülü stil bozulmuyor).
- **Gece sesi / diyalog** — Sessiz sahneleri yükseltip patlamaları kısan sıkıştırma zinciri. Tek tıkla açılır, tek tıkla orijinal sese dönülür.
- **İki altyazıyı birlikte göster** — Açılan izlerden birini ikincil altyazı yapar (ör. Türkçe + İngilizce aynı anda).
- **İntro / jenerik atlama** — Kurulu SponsorBlock ile konuşur: sıradaki atlanabilir aralığa atlar, kaç aralık yüklü olduğunu söyler.
- **Sonraki bölüm** — Dosya adından SxxExx çıkarıp aynı klasörde bir sonraki bölümü bulur. Yanlışlıkla atlamamak için iki aşamalı onay; istersen "otomatik geçiş" kalıcı olarak açılabilir.
- **Devam et / favoriler** — mpv'nin yarım kalan video kayıtlarını okuyup kaldığın yerden devam ettirir; beğendiğin videoları yıldızlar (ayrı JSON'da, altyazı klasörünü kirletmez).

### Düzeltmeler ve sağlamlaştırma
- Altyazı indirmede **üstüne yazma koruması** testlerle kilitlendi: aynı içerik ikinci kez indirilirse yeni dosya açılmıyor, farklı içerik `...tr.subdl2.srt` gibi yeni ada gidiyor, var olan dosya asla bozulmuyor.
- Menü tazeleme uosc varsa `update-menu` ile, yoksa kendi ASS çizimiyle yapılıyor — çift menü yok.
- Testler: **85 birim testi** + uosc render/tıklama kontrolleri. Her yeni satır için "tıkla → etkisini doğrula" testi var (ölü düğme yok).

### Kurulum
`mpv-trsub-setup.exe` dosyasını çalıştır veya `mpv-trsub.zip` içeriğini mpv.net klasörüne çıkar. Güncelleme mevcut ayarlarını silmez.

## 🇬🇧 English

### New: working tool rows under "Diğer işlemler" (Other actions)

Everything is in one menu and **every row actually does something when clicked**. No existing button was removed.

- **Sync status** — Syncing is no longer a black box. The panel shows the selected audio track, current stage, elapsed time, which engine ran (LAPSE/alass/ffsubsync), the applied offset (± seconds) and cue counts. Every attempted engine is listed with ✓/✗. The timer ticks live while the menu is open; **Cancel** and **Undo** are one click away.
- **Video profile** — Original / Fit / Fill / Stretch. The old "stretch / crop / autocrop" buttons are untouched; this row adds a clear one-shot choice on top.
- **Subtitle appearance** — Font size, vertical position, border thickness (+/−), white/yellow colour, and **keep ASS styling** so anime typesetting is not destroyed.
- **Night mode / dialogue** — Compression chain that lifts quiet scenes and tames loud ones. One click on, one click back to the original audio.
- **Show two subtitles at once** — Picks a track from the open subtitles as the secondary subtitle (e.g. Turkish + English simultaneously).
- **Intro / credits skipping** — Talks to the bundled SponsorBlock: jumps to the next skippable range and reports how many ranges are loaded.
- **Next episode** — Extracts SxxExx from the filename and finds the next episode in the same folder. Two-step confirmation to avoid accidental jumps; "auto advance" can be enabled persistently.
- **Resume / favourites** — Reads mpv's watch-later records to resume unfinished videos and stars the ones you like (stored in a separate JSON, so your subtitle folder stays clean).

### Fixes and hardening
- **No-overwrite protection** on downloads is now locked down by tests: identical content is not written twice, different content goes to `...tr.subdl2.srt`, and the existing file is never damaged.
- Menu refresh uses uosc's `update-menu` when available and the built-in ASS renderer otherwise — no duplicate menus.
- Tests: **85 unit tests** plus uosc render/click checks. Every new row has a "click it, verify the effect" test — no dead buttons.

### Install
Run `mpv-trsub-setup.exe`, or extract `mpv-trsub.zip` into your mpv.net folder. Updating keeps your existing settings.

<details>
<summary>Önceki sürümler / Previous releases</summary>

- **v1.2.10** — Windows installer fix, current baseline.
- **v1.2.7** — Installer repackaging and CI fixes.
- **v1.2.6 / v1.2.5** — Pre-release, marked BROKEN.

</details>
