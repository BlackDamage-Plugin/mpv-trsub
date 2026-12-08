# trsub — Arayüz İncelemesi ve Yeniden Tasarım (v1.4)

Tarih: 2026-12-08 · Kapsam: `scripts/trsub/main.lua` (uosc menüsü + ASS yedek menü) · Test: 146 test, hepsi yeşil.

---

## 1. Sorun neydi? (ölçtüğüm hâli)

Ana menü, 16 sağlayıcının **tüm sonuçlarını tek ekranda** açıyordu. Somut tablo:

| Ölçüm | Eski | Yeni |
|---|---|---|
| Ana menüde üst düzey satır | **30+** (5 eylem + 16 kaynak başlığı + her sonucun satırı + "Diğer kaynaklar") | **10** |
| Tip filmde tipik satır sayısı | 120–240 | 10 (açılış), "Sonuçlar" içinde kaynak kaynak |
| Kaydırma gereksinimi | Var (menü ilk açılışta taşıyor) | Yok |
| Alt bilgi (footnote) | 4 cümle birleşik, ~200 karakter | Tek satır, ne yapacağını söylüyor |
| Aynı menüde 3 farklı kavram | sonuçlar + ayarlar + API anahtarları yan yana | her biri kendi alt menüsünde |

Gözle görülen semptomlar:

1. **Kaynak başlıkları sonuçlarla karışıyordu.** `▸ AltyaziDB (12)` başlığı ile altındaki 12 satır aynı görsel ağırlıktaydı; kullanıcı nerede olduğunu kaybediyordu.
2. **Menü içinde menü içinde menü.** "Ayarlar ve araçlar" 4 grup, "Diğer işlemler" 7 satır, "Ağ / API ayarları" 9 satır — hepsi ana ekranın altında üst üste.
3. **İndirilenler listesi videonun yanındaki her `.tr` dosyasını ana ekrana basıyordu** (5 altyazı = 5 satır daha).
4. **Arama yoktu.** 100+ satırlık listede belirli bir sürümü (`YTS`, `WEB-DL`, `S01E03`) bulmak için gözle taramak gerekiyordu.
5. **Bayat satır riski.** Satır anahtarları sıra numarasıydı (`item_1`, `item_2`…). Liste yeniden kurulduğunda (bir sonuç düşünce) anahtar kayıyor, tıklanan satır yanlış altyazıya gidebiliyordu. Kara liste eklenince bu hata kaçınılmaz hale geldi — düzelttim.
6. **Sessiz tıklama.** Geçersizleşmiş bir satıra tıklanınca hiçbir şey olmuyordu (kullanıcı için "buton ölü").

## 2. Referans aldığım araçlar ve neyi aldım

| Araç | Dikkat çeken şey | trsub'a giren |
|---|---|---|
| **Bazarr** | Skor eşiği, upgrade penceresi, **kara liste** (kötü altyazıyı bir daha çekmez), HI/forced ayrımı, eşik altındaysa otomatik senkron | **Kara liste** (bu sürümde). Skor/eşik zaten vardı (`auto_min_score=45`). |
| **uosc** (kendi altyazı indiricisi) | Hash-first arama, tek satırlık arama, **menü araması** (yazmaya başlayınca filtre), `search_submenus` | Menü `search_style="palette"` + `search_submenus=true` → tüm alt menülerde anlık filtre |
| **mpv-subfinder** | Tek pencerede çok kaynaklı paralel arama, hash %93–99 skoru, ayarlanabilir satır yüksekliği | Paralel arama ve hash puanı zaten vardı; satır başına **kaynak rengi + en iyi puan** eklendi |
| **open-subtitle-identify** | "identify → match → score → download" tek zincir; keyless varsayılan | Menüde "En iyi eşleşme" tek satır olarak kaldı (zincirin sonucu) |
| **Jimaku / mpv-subversive** | Anime için AniList ID + bölüm numarası ile arama | Anizium/AnimeKalesi sağlayıcıları zaten var; menüde anime sonuçları `S01E03` etiketiyle görünüyor |
| **OpenSubtitles API** | `moviehash_match` bayrağı, release adı her zaman görünür, kalan kota | `HASH` ve `PAKET`/`HI`/`MT` etiketleri korundu, hint'te skor görünür |

Bunların dışında **uosc'un kendi menü API'si** (v5.13.0, repoda `scripts/uosc/elements/Menu.lua`) tek doğruluk kaynağıydı: `search_style`, `search_submenus`, `items`, `actions`, `keep_open` alanlarının hepsi oradan doğrulandı.

## 3. Yeni yapı

```
TR Altyazı — Inception.2010.mkv            ← tek ekran, 10 satır
├─ ⚡ En iyi eşleşme            [AltyaziDB] 92p · birebir sürüm
├─ ⏭  Sıradaki sonucu dene
├─ 🔍 Film / dizi ara…
├─ 📄 Sonuçlar (37)          ← kaynaklara göre alt menü
│   ├─ AltyaziDB (9)      en iyi 92p
│   │   ├─ Inception.2010.1080p.BluRay.x264-YTS   PAKET · HASH   ✓
│   │   └─ …  (⋯: sayfayı aç · kara listeye al)
│   ├─ OpenSubtitles (6)  en iyi 78p
│   ├─ …
│   └─ Kara listeyi temizle (2)
├─ ⏱  Eşitleme durumu
├─ ⚙  Ayarlar ve araçlar
├─ 🛠  Diğer işlemler
├─ 🌐 Ağ / API ayarları
├─ 📁 İndirilenler (3)       ← videonun yanındaki .tr dosyalar
└─ ⚠  Kaynak durumu (2)      ← hata/atlananlar: tıkla → ayarı aç
```

Kurallar:

- **Hiçbir özellik silinmedi.** Her eski satır bir yerde: sonuçlar → `Sonuçlar`, 16 kaynak başlığı → `Sonuçlar` alt menüsü, yerel altyazılar → `İndirilenler`, hata/atlananlar → `Kaynak durumu`, ayarlar/API/extras aynı yerinde.
- **Sayılar başlıkta** (`Sonuçlar (37)`, `İndirilenler (3)`, `Kaynak durumu (2)`) — açmadan durumu görüyorsun.
- **Açılırken boş ekran yok:** kaynak satırında `en iyi 92p` yazıyor, hangi kaynağa bakmaya değer olduğu belli.
- **ASS yedeği** (uosc yoksa) aynı sadeleşmeyi aldı: kaynak başına ilk 3 sonuç + `… +N sonuç`. Liste 240 satırdan ~40 satıra indi; `Tab`/`Shift+Tab` panelleri, `n`, `[`, `]`, `b`, `o` tuşları aynen çalışıyor.

## 4. Yeni yetenekler

1. **Arama paleti:** menü açıkken yaz → tüm alt menülerde filtre. `yts` yazınca 16 kaynağın içinden sadece YTS sürümleri kalır. (uosc: `search_style="palette"`, `search_submenus=true`)
2. **Kara liste:** sonuç satırının `⋯` menüsünden *"Bu altyazıyı kara listeye al"*. Bozuk senkronlu dosya bir daha önerilmez — `all_items`, `best_item`, menü ve ASS listesi hepsi filtreler. Kayıt `~~/trsub_extras.json` → `blacklist` dizisi (`sağlayıcı|id`). `Sonuçlar → Kara listeyi temizle (N)` ile geri alınır.
3. **Kararlı satır kimlikleri:** `item_<sağlayıcı>_<hash>` — liste değişse de tıklanan satır aynı altyazıyı indirir.
4. **Sessiz tıklama yok:** bayat satıra tıklanırsa "Bu satır artık geçerli değil — r: yeniden ara" uyarısı çıkar.
5. **Kaynak renkleri:** her sağlayıcı kendi renginde (16 sağlayıcının hepsi için `PROV_COLORS` tamamlandı; eskiden 7 taneydi, kalanı aynı maviye düşüyordu).

## 5. Teknik notlar / tuzaklar

- **Lua 5.1 kapsamı yine ısırdı:** kara liste yardımcıları `save_extras`'ı çağırıyordu, `save_extras` ise `local function` olarak *sonra* tanımlıydı → `attempt to call global 'save_extras' (a nil value)`. Çözüm: `local save_extras` ileri bildirimi (`HANDOFF.md`'deki kuralın aynısı).
- **Testler bu sınıfı yakalıyor:** `tests/test_uosc_menu_dead_buttons.py` menüdeki **her satırı ve her action'ı** çağırıp görünür tepki arıyor. Yeni yapıda yerel altyazılar alt menüye taşındığı için test artık alt menüleri özyinelemeli tarıyor.
- **`search_style="palette"` + `on_search` birlikte kullanılmaz:** arama uosc'nin kendi filtresiyle yapılıyor; elle arama ekranı (`trsub-search`) ayrı menü olarak duruyor.
- **`sync.py` uyarıları:** `extract_cue_starts_ms` ve `validate_synced_file` artık `with open(...)` kullanıyor (kapatılmamış dosya ResourceWarning'i gitti).

## 6. Sırada ne var? (istersen sonraki tur)

| Fikir | Kaynak | Neden değerli |
|---|---|---|
| **Skor bazlı otomatik upgrade** | Bazarr | İndirilen altyazıdan daha iyi aday düşerse bir defaya mahsus değiştir. `auto_download=best` var ama "mevcut dosyayı yükselt" yok. |
| **Eşik altıysa otomatik senkron** | Bazarr (`Score Threshold For Audio Sync`) | `score < 60` ise indirdikten sonra LAPSE/alass'ı kendiliğinden çalıştır. |
| **HI / forced / SDH filtresi** | Bazarr, SubFinder (SDH strip) | Gürültü etiketli satırları tek tuşla gizle. (`MT gizle` var; HI yok.) |
| **"Aynı sürümü indirenler" benzeri hızlı erişim** | OpenSubtitles | Menüde `HASH` işaretli satırı en üste sabitle. |
| **İndirme kotası göstergesi** | OpenSubtitles, uosc | API'nin `remaining` alanını alt bilgide göster (günde X indirme kaldı). |
| **Kara listeyi tek tek yönet** | Bazarr | Şu an "temizle" var; satır satır silme menüsü eklenebilir (extras alt menüsü). |

Bu maddelerin hiçbiri bu sürümde yapılmadı — bilerek tek turda "arayüz sadeleşsin, hiçbir şey kaybolmasın" hedefine odaklandım.


---

## 7. İkinci tur (aynı gün): "birkaç butonu bir bütün haline getir"

Kullanıcı notu: *"gerekirse farklı bir yaklaşımla birkaç butonu bir bütün haline getir, yerden tasarruf et."*
Yapılanlar — hiçbiri özellik kaybı değil:

| Önce | Sonra |
|---|---|
| "En iyi eşleşme" + ayrı "Sıradaki sonucu dene" satırı | **Tek kart:** Enter indirir, `⋯` içinde *uyum ayrıntısı · sıradaki · sayfa · kara liste* |
| Ayrı "Kaynak durumu (N)" ana satırı | `Sonuçlar → Kaynak durumu (N)` (aynı çocuklar, tıklama davranışı aynı) |
| "Kara listeyi temizle (N)" tek satır | `Sonuçlar → Kara liste (N)`: her girdi kaynak + dosya adıyla, tek tek geri alınabilir |
| Ana menü 30+ satır → 10 satır (1. tur) → **8 satır** | 8 satır, geri kalan her şey tek seviye derinde |

Aynı turda eklenen yetenekler (hepsi varsayılanda güvenli/kapalı):

- **HI filtresi** (`hide_hi`, menüden anlık): MT filtresinin kardeşi; "en iyi eşleşme" de HI olmayana kayar.
- **Puan hafızası + otomatik yükseltme** (`auto_upgrade`, `auto_upgrade_margin`): Bazarr'ın "upgrade" mantığı; dosya başına bir kez, mevcut dosya silinmez.
- **Eşik altı otomatik eşitleme** (`auto_sync_below`): puan düşükse indirme sonrası LAPSE/alass kendiliğinden çalışır.
- **Kota göstergesi** yapılmadı: backend şu an `remaining` alanını döndürmüyor; sahte veri göstermemek için bilerek atlandı.

Test: `tests/test_ui_v14_features.py` (kara liste turu + HI filtresi uçtan uca) eklendi → toplam **148 test yeşil**.
