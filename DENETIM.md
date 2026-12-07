# Denetim Raporu — "Bunları yapmış mıydık?"

**Tarih:** v1.2.7 sonrası
**Yöntem:** İddia değil, kod araması. Her satırda `grep`/`sed` ile doğrulandı.
**Sorulan liste:** 12 özellik + 3 "test/teslim" maddesi.

---

## Kısa cevap

**Hayır, o liste bizim yaptığımız iş değil.** O liste bir **yol haritası /
öneri listesi**. İçindeki 12 özelliğin **9'u hiç yok**, 3'ü kısmen var.
Ayrıca listenin sonundaki 3 madde **eski ve artık yanlış**:

- ❌ *"Yeni EXE/ZIP oluşturulmadı, v1.2.2'de yok"* → **v1.2.7 yayınlandı**,
  EXE 30.995.007 bayt, ZIP 45.060.180 bayt, `draft=false`.
- ❌ *"±0,1 saniye ayarı doğrulanmadı"* → kodda **±0,1 sn diye bir ayar yok**;
  `resync_step` varsayılanı **0,5 sn**, ayarlanabilir. ±0,1 diye bir özellik
  hiç yazılmadı.
- ❌ *"geçen süre eklendi"* → **eşitleme için geçen süre göstergesi yok**.
  Kodda bulunan tek `elapsed` alanı **sağlayıcı arama süresi** (log satırı).

Yani o metin, muhtemelen **başka bir ajanın/sohbetin öneri listesi**. Bizim
dalın gerçek durumu aşağıda.

---

## Tek tek denetim (12 özellik)

| # | Özellik | Durum | Kanıt |
|---|---|---|---|
| 1 | Sistem kontrol ekranı (motor/FFmpeg/disk/hata) | ❌ **YOK** | `disk_space`, `shutil.disk`, `check_system` aramaları boş. Sadece "Python bulunamadı", "Eşitleme motoru bulunamadı" gibi tek satırlık OSD mesajları var |
| 2 | Ayrıntılı eşitleme durum paneli (seçili ses, aşama, sonuç) | ❌ **YOK** | Eşitleme yalnızca OSD metniyle bildiriliyor ("Eşitleniyor…", "Eşitleme başarısız: …"). Aşama/ses/seviye gösteren panel yok |
| 3 | Eşleşme uyumunu anlaşılır gösterme | 🟡 **KISMEN** | `uosc_item_hint()` puana göre **renk** veriyor (≥45 yeşil, ≥15 mavi, altı gri) + `S01E02`, fps, yazar. Ama "sürüm uyumu" yazılı bir açıklama **yok**; "senkron garantisi değildir" uyarısı **yok** |
| 4 | Dosya koruma / üzerine yazma onayı | 🟡 **KISMEN** | `resync_subtitle` orijinali **`.bak` olarak koruyor** (`trsub.py:329,395`), `restore_backup` ile geri dönüş var. Ama **indirme** tarafında "dosya zaten var" onayı/akışı **yok** |
| 5 | Görüntü profilleri (orijinal/sığdır/doldur/uzat) | ❌ **YOK** | `crop_stretch.lua` içinde 3 ayrı toggle var (`toggle_stretch`, `toggle_crop`, `toggle_autocrop`) — bunlar alt çubukta **ayrı butonlar**. "Profil" diye birleştirme yok |
| 6 | Altyazı görünüm paneli (boyut/renk/kenarlık/konum) | ❌ **YOK** | `sub-font-size`, `sub-color`, `sub-pos` aramaları `main.lua`'da boş. mpv'nin kendi ayarları kullanılıyor, bizim panelimiz yok |
| 7 | Gece sesi / diyalog sıkıştırma | ❌ **YOK** | `acompressor`, `dynaudnorm`, `lavfi`, `af ` aramaları boş |
| 8 | Akıllı sonraki bölüm | ❌ **YOK** | `auto_next`, `next_episode` aramaları boş |
| 9 | İki altyazıyı birlikte gösterme | ❌ **YOK** | `secondary-sub` araması boş (mpv'de özellik var, biz kullanmıyoruz) |
| 10 | Sahne işaretleri (bookmark) | ❌ **YOK** | `bookmark`, `mark_time` aramaları boş |
| 11 | İntro/jenerik atlama | ❌ **YOK** | `scripts/sponsorblock.lua` **depoda var ve kuruluyor** ama trsub menüsüyle **hiç bağlanmamış**; trsub içinde intro kodu yok |
| 12 | İzleme geçmişi + favoriler menüsü | ❌ **YOK** | `favorite`, `watch_later`, `kaldigin` aramaları boş. Sadece `mpv.conf`'ta `save-position-on-quit=yes` (kaldığın yerden devam) — **görünür liste yok** |

**Sonuç: 9 özellik hiç yok, 2 kısmen, 1 hiç (favoriler).**
Tamamlanmış: **0.**

---

## Peki gerçekte ne yaptık? (v1.2.2 → v1.2.7)

Listedeki 12 özellikten **hiçbiri** değil. Yaptığımız şey şu üç başlıkta:

### A) Altyazı arama/indirme altyapısı (v1.2.2–v1.2.4)

- Yeni sağlayıcılar: `altyazidb_api`, `animekalesi`, `subf2m`, `thesubtitledb`,
  `tvsubtitles` (+ mevcut `turkcealtyazi`, `anizium`)
- `KAYNAKLAR.md` (kaynak araştırması), `PROVIDER_RESEARCH.md`
- Yerel mekanikler testleri, sağlayıcı kayıt testleri

### B) Eşitleme motoru (v1.2.0–v1.2.2)

- `scripts/trsub/backend/sync.py` (661 satır): LAPSE v2.6.0 + alass v2.0.0/FFmpeg
- Alt+Z ile geri alma, `.bak` koruması, 4K remux hız yolu
- `SYNC_ENGINES.md`, lisanslar (`licenses/lapse-GPL-3.0.txt` vb.)

### C) Arayüz — asıl uğraştığımız kısım (v1.2.3–v1.2.7)

- **Araç şeridi/paneli**: alt çubuktaki ↻ butonuna **sağ tık** → imlecin üstünde
  9 butonlu ASS paneli (eşitle, geri al, ±0,5 sn, ±5 sn, yedeğe dön, klasör, sil)
- Üç giriş noktası: sağ tık / satır ikonu / "Diğer işlemler" menü satırı
- v1.2.5: alt çubuk butonlarının çoğu kayboldu (virgül hatası) → v1.2.6'da düzeldi
- v1.2.5: satır ikonu + menü satırı yanlışlıkla silindi → v1.2.6'da geri geldi
- v1.2.7: **↻ butonu hiç çizilmiyordu** (`render()` nil döndürüyordu) → düzeldi
- v1.2.7: **↻ butonuna sol tık Lua hatası** veriyordu (ileri bildirim eksik) → düzeldi
- `thumbfast` "install standalone mpv" hatası kaldırıldı (varsayılan kapalı)

### D) Test altyapısı (asıl kazanç)

- `tests/uosc_render_check.py` — **gerçek uosc'yi** çalıştırıp çizimi ölçer
- `tests/test_ui_clicks.py` — 5 buton tıklama testi
- `tests/harness.py` — lupa ile `main.lua`'yı gerçekten çalıştırır
- Toplam **69 birim testi** + harness + render testi

---

## Peki sıradaki iş ne olmalı?

Önerilen "sistem kontrol ekranı + eşitleme paneli" **mantıklı** — ama sıralamayı
değiştiririm. Sebep: son 3 sürümde **bozuk çıkan şey arayüzdü**, özellik eksikliği
değil. Yeni özellik eklemeden önce ekranda ne olduğunu **kullanıcı doğrulasın**.

### Öncelik 1 — Doğrulama (yeni özellik değil)

Kullanıcı v1.2.7'yi kurup ekran görüntüsü atmalı. Üç soru:

1. ↻ ikonu alt çubukta **görünüyor** mu? (v1.2.7'nin asıl iddiası)
2. Sağ tık → panel **açılıyor** mu, butonlar çalışıyor mu?
3. Çeviri butonu menüyü **açıyor** mu?

Bu üçü "evet" olmadan yeni özellik eklemek, çürük zemine bina dikmek.
`tests/uosc_render_check.py` çıktısıyla kullanıcının ekran görüntüsü
**birebir** karşılaştırılabilir (ikon sırası aynı olmalı).

### Öncelik 2 — Sistem kontrol ekranı (listede #1)

En çok işe yarayan, en az riskli olan bu. Çünkü:
- Hata mesajları şu an **dağınık OSD metinleri** ("Python bulunamadı",
  "Eşitleme motoru bulunamadı", "Eşitleme başarısız: …")
- Tek panelde toplanınca kullanıcı neyin eksik olduğunu **görür**
- Yeni bir çizim mekanizması gerektirmez: mevcut uosc menüsüne bir satır +
  `cmd = "diagnose"` backend komutu yeterli

Önerilen içerik: Python sürümü, LAPSE var/yok, alass var/yok, FFmpeg var/yok,
disk boş alanı, desteklenen biçimler, `scripts/trsub/bin/` içeriği, son hata.

### Öncelik 3 — Eşitleme durum paneli (listede #2)

Şu an eşitleme "kara kutu": OSD "Eşitleniyor…" diyor, sonra sonuç geliyor.
Panel şunları göstermeli: seçili ses izi (dil + sıra), aşama
(hazırlık → ses çıkarma → hizalama → yazma), geçen süre, kullanılan motor
(LAPSE/alass), yapılan kaydırma miktarı (sn), çıktı dosyası.

Bunun için `sync.py`'nin aşama bildirimi (`progress` callback) eklemesi gerekir —
şu an sadece başlangıç/sonuç var.

### Öncelik 4 — Eşleşme uyumu (listede #3)

Mevcut puan + renk var; eksik olan **yazılı açıklama**. Örnek:

```
82p  ✓ Bölüm uyumlu (S01E05)  5p  ⚠ Farklı sürüm olabilir — senkron garantisi değildir
```

Bu, `uosc_item_hint()` içinde 10 satırlık bir değişiklik. Risk düşük, fayda yüksek.

### Öncelik 5 — Dosya koruma (listede #4)

`resync` tarafı zaten `.bak` ile koruyor. Eksik olan **indirme** tarafı:
aynı isimde dosya varsa `foo (2).srt` gibi yanına yaz veya onay sor. Bu da
küçük ve riskli olmayan bir iş.

### Sonra: görsel/izleme özellikleri (5–12)

Bunlar **yeni özellik**, hata düzeltmesi değil. Hepsini bir sürümde yığmak
v1.2.5/v1.2.6'daki gibi "bir şeyi düzeltirken başkasını bozma" riskini artırır.
Tek tek, her biri kendi testiyle.

Not: **#11 intro atlama** neredeyse bedava — `scripts/sponsorblock.lua` zaten
kurulu ve çalışıyor, sadece trsub menüsüne bir satır ile bağlanması gerek.

---

## Özet tablo

| | |
|---|---|
| Listede tamamlanmış özellik | **0 / 12** |
| Kısmen | 2 (#3 puan+renk, #4 .bak koruması) |
| Hiç yok | 10 |
| "v1.2.2'de yok" iddiası | **Yanlış** — v1.2.7 yayında |
| "±0,1 sn ayarı" iddiası | **Yanlış** — öyle bir ayar hiç yazılmadı (varsayılan 0,5) |
| "geçen süre eklendi" iddiası | **Yanlış** — eşitleme süresi göstergesi yok |
| Gerçekte yapılan | Arama altyapısı + eşitleme motoru + araç paneli + **test altyapısı** |
| Sıradaki iş | Önce **kullanıcı doğrulaması**, sonra sistem kontrol + eşitleme paneli |
