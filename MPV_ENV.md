# MPV_ENV — Gerçek mpv.net Çalışma Ortamı ve Geliştirici Kuralları

Bu belge, kullanıcının paylaştığı Windows `mpv.net` ortamı ve gerçek oynatıcıda rapor ettiği test kurallarının özetidir. Sürüm/yerel kurulum bilgileri kullanıcı bildirimidir; Arena sandbox kullanıcının `%APPDATA%` klasörüne veya Windows oynatıcıya erişemez.

> **Önemli:** Hedef oynatıcının (`%APPDATA%\mpv.net`) tüm yapılandırma ve eklenti dosyaları — **`uosc v5.13.0` kaynak kodu dâhil** — bu depoda birebir yer alır. `uosc` veya `mpv` davranışını tahmin etmek yerine doğrudan bu depodaki dosyalara bakın.

---

## 1. Kullanıcının Bildirdiği Kurulu Sürümler

| Bileşen | Sürüm / Konum |
|---|---|
| **İşletim Sistemi** | Windows (PowerShell 5.1) |
| **Oynatıcı** | `mpv.net 7.1.2.0+96afc62165b5a1df186fc79c58813f37061ace9a` (`C:\Program Files\mpv.net\mpvnet.exe`) |
| **libmpv çekirdeği** | `mpv v0.41.0-60-g85bf9f4ff` (`C:\Program Files\mpv.net\libmpv-2.dll`) |
| **Arayüz (OSC)** | `uosc v5.13.0` (`scripts/uosc/` — tam kaynak kodu depoda) |
| **Python** | `Python 3.11.9` (`PATH` içinde `python.exe`) |
| **Arşiv açıcı** | `7z.exe` (`C:\Windows\system32\7z.EXE`) + yerleşik `tar.exe` |

---

## 2. Depodaki `%APPDATA%\mpv.net` Dosyaları (Tek Tık Kurulum Kapsamı)

`KURULUM.bat` / `install-windows.ps1` çalıştırıldığında aşağıdaki tam profil `%APPDATA%\mpv.net` içine kurulur:

- `mpv.conf` — Oynatıcı ayarları (`osc=no`, `osd-bar=no`, `border=no`, `hwdec=auto`, altyazı varsayılanları)
- `input.conf` — Kısayollar (`Ctrl+t` TR altyazı menüsü, `c` / `Ctrl+c` siyah bar kırpma & ekranı uzatma, fare/tekerlek/duraklatma standart mpv davranışları)
- `script-opts/uosc.conf` — Alt kontrol çubuğu (sol tarafta `translate` / `文A` TR Altyazı butonu, sağ tarafta siyah bar kırpma & ekran uzatma butonları)
- `script-opts/trsub.conf` — `trsub` ayar şablonu (API anahtarları, DoH, proxy, sağlayıcı öncelikleri)
- `scripts/uosc/` — `uosc v5.13.0` tam paketi (`elements/Menu.lua` dâhil)
- `scripts/trsub/` — `main.lua` + Python `backend/`
- `scripts/crop_stretch.lua` — Otomatik siyah bar kırpma + ekranı doldurma/uzatma
- `scripts/autoload.lua` — Klasördeki sıradaki bölümleri otomatik oynatma listesine ekleme
- `scripts/quality-menu.lua` — YouTube / akış kalite seçici
- `scripts/sponsorblock.lua` — YouTube sponsor atlama
- `scripts/thumbfast.lua` — İlerleme çubuğu önizleme küçük resimleri
- `fonts/uosc_icons.otf`, `fonts/uosc_textures.ttf` — `uosc` simge ve doku fontları

### Bilinçli Olarak Hariç Tutulanlar
- `settings.xml` (kişisel izleme geçmişi / mpv.net yerel tercihleri)
- `trsub.log`, `trsub_cache/` (yerel çalışma zamanı çıktıları ve önbellek)
- `C:\Program Files\mpv.net\mpvnet.exe`, `libmpv-2.dll` (~117 MB ikili dosyalar; resmi mpv.net kurulumundan gelir)
- Kullanıcı API anahtarları (`trsub.conf` içinde sadece boş şablon tutulur)

---

## 3. Gerçek `uosc v5.13.0` ve Windows `libmpv` Kuralları (KRİTİK)

Kullanıcı bu kuralları gerçek `libmpv-2.dll` + `uosc v5.13.0` üzerinde canlı test ettiğini bildirdi (2026-12-07). Sandbox ajanı bu Windows testini bağımsız olarak tekrarlayamamıştır:

### 3.1 `uosc` Menü API'si (`scripts/uosc/elements/Menu.lua` üzerinden doğrula)
- **Arama / metin girişi (`on_search`):** `on_search = "callback"` kullanılmalıdır (`Menu.lua` satır 1349–1361). Bu modda `menu.callback` hedefine `{type = "search", query = "...", menu_id = "..."}` JSON olayı gönderilir.
  - **YAPMA:** `on_search = { SCRIPT_NAME, "uosc-search-cb" }` gibi tablo geçme! Gerçek `uosc` bunu `mp.command_native({"trsub", ...})` olarak çalıştırır ve `Command 'trsub' not found` hatasıyla başarısız olur.
  - **`search_debounce = 0` ve boşluk (`SPACE`) tuzağı:** `search_debounce = 0` kullanıldığında `uosc` her tuşta `type = "search"` gönderir (büyüteç tıklamasını ve `Enter -> search_submit` yolunu kapatır; `Menu.lua` satır 1260–1263, 1729). `selected_index = 1` olan tıklanabilir gönder düğmesi (`manual-search-submit` / `setting-save`) hem fare tıklamasıyla hem `Enter` ile `type = "activate"` tetikler. **`type = "search"` içinde ASLA `q == previous` ile otomatik gönderim yapma** — aksi hâlde kullanıcı `"Ballerina "` yazarken boşluğa bastığı anda trim sonrası önceki sorguya eşitlenip arama penceresini kapatır!
- **`Empty` ekranını önleme:** Arama veya ayar girişi paletlerinde `items = {}` bırakma; en az bir pasif bilgi satırı ekle (`selectable = false`), yoksa `uosc` ortada `"Empty"` gösterir.
- **Renkli / 2 satırlı öğeler:** `item.ass_safe_title` ve `item.ass_safe_hint` alanları `uosc` tarafından doğrudan ASS biçimiyle çizilir (`\N` ile 2. satır, `{\c&H...&}` ile renk). Düz `item.title` ise genişlik hesabı ve filtreleme için temiz metin olarak tutulmalıdır.
- **Hover silme butonu:** İndirilen/yerel altyazı satırlarında `actions = { { name = "delete_sub", icon = "delete", label = "..." } }` tanımlanır; `uosc` bunu satırın üstüne gelince tıklanabilir silme ikonu olarak gösterir.

### 3.2 `input.conf` ve Orijinal mpv.net / uosc UX Kuralı
- **`input.conf` içine ASLA `#!` veya `#menu:` satırları ekleme!**
  - `#!` eklemek `uosc`'un kendi 3 çizgili (hamburger) menüsünü tamamen siler ve sadece `#!` satırlarını gösterir.
  - `#menu:` eklemek `mpv.net`'i özel menü moduna geçirip normal fare tıklaması/ses kaydırması/tıklayarak duraklatma davranışlarını bozabilir.
- `trsub` kısayolu yalnızca `Ctrl+t` (`input.conf`) ve `uosc.conf` alt çubuğundaki `translate` (`文A`) simgesi üzerinden bağlanır.

### 3.3 Windows `libmpv-2.dll` Alt Süreç ve Script Yükleme Kuralları
- **ASLA `scripts/trsub.lua` veya `scripts/uosc.lua` loader shim dosyası ekleme!** Gerçek `mpv` / `mpv.net` zaten `scripts/<klasör>/main.lua` dosyalarını otomatik yükler. Tek dosyalı bir `scripts/trsub.lua` içinde `mp.get_script_directory()` çağrısı gerçek `mpv`'de `nil` döner, fatal Lua hatası verir ve `trsub` script adını kilitleyerek `文A` butonunun (`script-binding trsub/menu`) açılmasını engeller!
- **Windows'ta `stdin_data` çalışmaz:** `libmpv` win32 `subprocess-win.c` uygulaması `stdin_data` parametresini desteklemez (Python boş girdi alır). İstek JSON'ı her zaman `%TEMP%\trsub_req_*.json` dosyasına yazılıp `argv[1]` ile geçirilir ve iki tarafta da temizlenir.
- **Video açık değilken (idle mode) `playback_only = false`:** `mpv` boşta iken `playback_only = true` ile başlatılan alt süreçleri anında iptal eder. Başlıkla arama veya kaynak doğrulama gibi videosuz çalışabilen işlemlerde `(media.path or "") == ""` ise `playback_only = false` geçilmelidir.
- **Konsol penceresi:** `mpv` alt süreçleri `CREATE_NO_WINDOW` ile başlatır; `python` konsol titremesi yapmadan çalışır.

### 3.4 Dil, Bağımlılık ve Sağlayıcı Sözleşmeleri
- `scripts/trsub/main.lua`: **Lua 5.1 / LuaJIT uyumlu** kalmalı (`goto`, `//`, `for` döngü değişkenine atama yok).
- `scripts/trsub/backend/*.py`: **Yalnızca Python 3.7+ standart kütüphanesi** (harici pip paketi ekleme; `lupa` yalnızca `tests/harness.py` içindir).
- **Etkin sağlayıcı filtresi (2026-12-07):** Kullanıcının isteğiyle kapanmış veya tekrarlanabilir biçimde erişilemeyen `anisub`, `planetdp`, `onsraman`, `podnapisi` sağlayıcıları aktif listeden ve kayıt defterinden çıkarıldı. Geçerli hata alan etkin sağlayıcılarda gerçek hatayı göster; CAPTCHA/anti-bot PoW korumalarını (ör. WordPress Hashcash 403) atlatmaya çalışma. Aktif set: `cache`, `altyazidb`, `opensubtitles`, `turkcealtyazi`, `subdl`, `subsource`, `subtitlecat`.
- **Test komutu:**
  ```powershell
  python -m unittest discover -s tests -p 'test_*.py' -v
  python tests/harness.py
  ```
