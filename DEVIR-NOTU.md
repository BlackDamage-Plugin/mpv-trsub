# mpv-trsub — Devir / Handoff Notu

**Amaç:** Bu dosyayı başka bir yapay zekâ ajanına (veya geliştiriciye) verip işi
kaldığı yerden sürdürmesini sağlamak. Her şey tek dosyada: durum, mimari,
yapılan düzeltmeler, test komutları, yayın akışı ve **bilinen tuzaklar**.

Son güncelleme: v1.2.7 yayınından hemen sonra.

---

## 1. Tek satırlık durum

`BlackDamage-Plugin/mpv-trsub` deposunda **v1.2.7 yayınlandı** (`7042b02`).
Alt çubuktaki trsub (↻) butonu artık çiziliyor ve tıklamalara cevap veriyor.
Bilinen açık bir hata yok. **Sıradaki iş: gerçek Windows/mpv.net makinesinde
kurulum testi** (aşağıdaki Bölüm 9).

---

## 2. Depo ve dallar

| | |
|---|---|
| Depo | `https://github.com/BlackDamage-Plugin/mpv-trsub` |
| Çalışma dalı | `arena/c65ff407-mpv-trsub` |
| Dalın ayrıldığı nokta | `main` @ `8591f3a` |
| Son commit | `7042b02` |
| CI iş akışı | `.github/workflows/build-installer.yml` (Windows) |
| Yayın | `gh release` — etiket `vX.Y.Z`, hedef = dalın commit'i |

> **Kural:** Yalnızca bu dalda çalış. Başka dal oluşturma/geçme, dalı yeniden
> adlandırma. Yayın sadece bu dalın commit'inden çıkar.

### commit geçmişi (yeniden eskiye)

```
7042b02  CI: NSIS kurulumunu saglamlastir
92c2a6d  test: lupa yoksa test_ui_clicks atlanir
2bec2ab  v1.2.7: trsub butonu cizilmiyordu (render nil) + sol tik Lua hatasi
62294e1  v1.2.6: alt cubuktaki kayip butonlari kurtar + silinen ozellikleri geri koy
e32a827  v1.2.5: arac paneli sag tik ile aciliyor        <-- BOZUK (pre-release)
63d6b82  v1.2.4: arayuz kilitlenmesini duzelt
7c1eb40  test: arac seridi regresyon testleri
b03dd6f  v1.2.3: altyazi eylemleri tek arac seridinde
45a5c71  v1.2.2: LAPSE/alass esitlemesi + elle mekanikler
8591f3a  (main) baslangic
```

`v1.2.5` ve `v1.2.6` GitHub'da **Pre-release + "BOZUK" notu** ile işaretli.
`Latest` = `v1.2.7`. Bunları geri almaya kalkma.

---

## 3. Mimari — hangi dosya ne yapar

```
scripts/trsub/main.lua              2781 satır — EKLENTİNİN TAMAMI (Lua)
  ├─ arama / sağlayıcı / indirme akışı
  ├─ uosc menüsü (build_uosc_menu → JSON → uosc open-menu)
  ├─ kendi ASS menüsü (uosc yoksa yedek)
  ├─ araç şeridi (tools_* fonksiyonları, ASS ile çizilir)
  └─ ↻ butonunun script-message işleyicileri

scripts/uosc/elements/TrsubToolsButton.lua   50 satır — ÖZEL BUTON (bizim)
scripts/uosc/elements/Controls.lua          503 satır — uosc (yamalı: 3 yer)
scripts/thumbfast.lua                       uosc (yamalı: disable seçeneği)

script-opts/uosc.conf        alt çubuk dizilimi (controls= satırı) — ÇOK KRİTİK
script-opts/thumbfast.conf   YENİ: varsayılan kapalı
script-opts/trsub.conf       kullanıcı ayarları / API anahtarları

tests/harness.py             lupa ile main.lua'yı gerçekten çalıştıran entegrasyon
tests/uosc_render_check.py   YENİ: gerçek uosc'yi çalıştırıp çizimi ölçer
tests/test_ui_clicks.py      YENİ: buton tıklama davranışları (5 test)
tests/test_*.py              64 birim testi

installer/mpv-trsub.nsi      NSIS kurucu
tools/package.py             mpv-trsub.zip üretir + doğrular
RELEASE_NOTES.md             iki dilli sürüm notları (TR önce, EN sonra)
```

### Akış: kullanıcı ↻ butonuna basınca ne olur

```
uosc Controls.lua  →  'trsub-sync' shorthandi  →  'toolbar:sync'
                   →  kind == 'toolbar' dalı   →  TrsubToolsButton:new(...)
                        on_click        → script-message-to trsub trsub-sync-toggle
                        on_right_click  → script-message-to trsub trsub-tools-open

trsub/main.lua  trsub-sync-toggle  → sync_active_subtitle()   (LAPSE / alass)
                trsub-tools-open   → open_tools(path)         (ASS araç şeridi)
```

### Alternatif giriş noktaları (hepsi aynı paneli açar — SİLME)

1. Alt çubuktaki ↻ butonuna **sağ tık** → `trsub-tools-open`
2. Altyazı satırındaki **tune ikonu** → `sub_tools` → `open_tools(p)`
3. **"Diğer işlemler → Altyazı araçları"** menü satırı → `tools_bar` → `open_tools`

---

## 4. v1.2.7'de düzeltilen iki hata (tekrar bozmayın)

### Hata A — buton hiç çizilmiyordu

uosc ana çizim döngüsü (`scripts/uosc/lib/utils.lua`):

```lua
local result = element:maybe('render')
if result then ass:merge(result) end     -- YALNIZCA dönen değer ekrana basılır
```

Bizim buton `Button.render(self)` çağırıp sonucu **döndürmüyordu** → çizim
çöpe gidiyordu. Butonun tıklama alanı vardı, ikonu yoktu.

**Doğru biçim:**

```lua
function TrsubToolsButton:render()
    local ass = Button.render(self)          -- <-- MUTLAKA yakala
    if self:get_visibility() <= 0 then return ass end
    cursor:zone('secondary_click', self, function() ... end)
    return ass                               -- <-- MUTLAKA döndür
end
```

### Hata B — sol tık Lua hatası

`sync_active_subtitle` / `undo_sync_subtitle` dosyanın **sonunda** (`local function`)
tanımlıydı, ↻ butonunun işleyicisi ise **başında**. Lua'da `local function`
tanımından önce o ad **nil**'dir:

```
attempt to call global 'sync_active_subtitle' (a nil value)
```

Çözüm (hâlâ kodda, `main.lua` ~1754):

```lua
local sync_active_subtitle, undo_sync_subtitle   -- ileri bildirim
```

ve tanımlar `local function` yerine `function` (yani o yerel değişkene atama).

> **Kural:** `main.lua`'da yeni bir fonksiyonu, kendisinden önceki koddan
> çağıracaksan **önce ileri bildirim yap**. Bu dosya tek parça ve sıralı
> çalışıyor.

---

## 5. v1.2.5–v1.2.6'da düzeltilen hatalar (geri getirmeyin)

### `controls=` satırına **virgül yazma**

```ini
# YANLIŞ — uosc buradan böler:
<video>trsub-sync?sol tik = esitle, sag tik = panel
                                   ^ virgül -> sahte buton -> uosc "unknown
                                     element kind" -> break -> SONRAKİ TÜM
                                     BUTONLAR KAYBOLUR
# DOĞRU:
<video>trsub-sync?Sol tik = esitle / Sag tik = panel
```

uosc `controls` değerini virgülden ayırır (`Controls.lua` init_options).
tooltip içinde **virgül yasak**. Aynı şekilde `?` (tooltip), `#` (badge) ve
`:` (parametre) ayırıcılarına dikkat.

### Var olan hiçbir UI öğesini silme

Kullanıcı bunu açıkça düzeltti: *"ekle dedim, var olanları çıkar/sil mi dedim"*.
Satır ikonu (`sub_tools`) ve `tools_bar` menü satırı **kalmalı**. Yeni özellik
= **ekleme**, mevcut olanın yerine geçme değil.

### İç içe (nested) alt menü yok

Menüler **yukarı** açılır (imlecin/butonun üstünde), aşağı değil.

---

## 6. Test komutları (hepsi geçiyor: 69 birim + harness + uosc)

```bash
# 1) birim testleri
python3 -m unittest discover -s tests -p "test_*.py"

# 2) entegrasyon (lupa gerekir) — main.lua'yı gerçekten çalıştırır
python3 tests/harness.py

# 3) YENİ: gerçek uosc'yi çalıştırıp çizimi ölçer (buton görünüyor mu?)
DW=1568 DH=882 python3 tests/uosc_render_check.py

# 4) paketleme + doğrulama
python3 tools/package.py
```

### lupa kurulumu (entegrasyon testleri için şart)

```bash
python3 -m venv /tmp/venv
/tmp/venv/bin/pip install lupa pillow fonttools pyyaml
```

`lupa` yoksa `tests/test_ui_clicks.py` otomatik **skip** olur (CI'da test adımı
lupa kurulumundan ÖNCE koşuyor — bu yüzden skip şart, silme).

### `tests/uosc_render_check.py` ne yapıyor

Gerçek `scripts/uosc/main.lua` + `elements/Controls.lua` + `Button.lua` +
`TrsubToolsButton.lua`'yı sahte bir mpv API'si üzerinde **aynen uosc gibi**
başlatır, **gerçek** `script-opts/uosc.conf`'u okur, sonra şunları iddia eder:

- `toolbar` kontrolü yerleşimde var mı, kutusu sıfır değil mi
- `render()` **nil değil**, ikon `sync`, konum `\pos(`, ekran içinde
- eski butonların hepsi duruyor mu (`menu subtitles translate undo prev play next
  aspect_ratio crop fit_screen crop_free graphic_eq`)
- sol tık → `trsub-sync-toggle`, sağ tık → `trsub-tools-open`
- çeviri butonu → `trsub-menu` → uosc `open-menu`

---

## 7. Yayın (release) akışı — sırayla

```bash
# 0) sürüm numarasını 3 yerde birden çıkar
#    .github/workflows/build-installer.yml  -> inputs.version.default
#    scripts/trsub/backend/trsub.py         -> VERSION
#    README.md                              -> başlıktaki (vX.Y.Z)

# 1) RELEASE_NOTES.md'yi güncelle (TR ÖNCE, EN SONRA, eskiler <details> içinde)

# 2) testler + paket
python3 -m unittest discover -s tests -p "test_*.py"
python3 tests/harness.py
DW=1568 DH=882 python3 tests/uosc_render_check.py
python3 tools/package.py          # mpv-trsub.zip yeniden üretilir - commit'e dahil

# 3) commit + push
git add -A && git commit -m "vX.Y.Z: ..."
git push origin arena/c65ff407-mpv-trsub

# 4) etiket çakışmasın (CI, etiket varsa yayını düşürür)
gh release delete vX.Y.Z --cleanup-tag --yes   # "not found" derse sorun yok

# 5) CI'ı ELLE tetikle (bot push'u workflow çalıştırmaz)
gh workflow run build-installer.yml --ref arena/c65ff407-mpv-trsub \
  -f version=X.Y.Z -f publish_release=true

# 6) izle
gh run list --workflow=build-installer.yml --limit 1 --json databaseId --jq '.[0].databaseId'
gh run view <ID> --json status,conclusion --jq '.status+" "+.conclusion'

# 7) doğrula
gh release view vX.Y.Z --json tagName,isDraft,assets \
  --jq '.tagName+" draft="+(.isDraft|tostring), (.assets[]|.name+" "+(.size|tostring))'
```

**Beklenen çıktı:** `mpv-trsub-setup.exe` ≈ 31 MB, `mpv-trsub.zip` ≈ 45 MB,
`draft=false`.

### CI'da hata ayıklama

`gh run view --log` bu ortamda **TLS EOF** veriyor. Çalışan yol:

```bash
# hangi adım düştü
gh api repos/BlackDamage-Plugin/mpv-trsub/actions/runs/<RUN_ID>/jobs \
  --jq '.jobs[] | .name, (.steps[] | select(.conclusion=="failure") | "  FAILED: " + .name)'

# ::error:: annotation'ları (asıl hata mesajı buradadır)
gh api repos/BlackDamage-Plugin/mpv-trsub/check-suites/<SUITE_ID>/check-runs \
  --jq '.check_runs[0].id'                       # -> check_run id
gh api repos/BlackDamage-Plugin/mpv-trsub/check-runs/<CHECK_RUN_ID>/annotations \
  --jq '.[] | .annotation_level + ": " + .message'
```

`v1.2.7`'nin ilk CI denemesi tam olarak bu yolla çözüldü: hata kodumuzda değil,
`NSIS makensis.exe not found` idi; `choco install nsis` hiçbir yere kurmuyordu.
Artık iş akışı choco → resmî NSIS 3.10 setup → `Program Files` altında arama
sırasını deniyor ve bulduğu dizini `GITHUB_PATH`'e ekliyor.

---

## 8. Asla denenmeyecek / bilinen tuzaklar

| Tuzak | Sonuç / çözüm |
|---|---|
| `controls=` tooltip'ine virgül | sonraki tüm butonlar kaybolur |
| `render()`'dan değer döndürmemek | buton hiç çizilmez (v1.2.6 hatası) |
| `local function`'ı çağrıldığı yerden sonra tanımlamak | `nil` çağrısı (v1.2.6 hatası) |
| uosc'ye iç içe alt menü kurmak | kullanıcı reddetti |
| Mevcut butonu/menü satırını silmek | kullanıcı reddetti |
| `%.1f` ile `\1c&H…&` biçimlendirmek | ASS rengi bozulur |
| `%d` / `%s` uyuşmazlığı | Lua hatası |
| Lua→Python test kancasında biçimli string döndürmek | tablo döndür |
| Etiket zaten varsa yayın | CI düşer → önce `gh release delete --cleanup-tag` |
| Bot push'unun workflow tetiklemesini beklemek | her zaman `gh workflow run --ref` |
| `gh run view --log` | TLS EOF → yukarıdaki `gh api` yolu |
| NSIS `makensis` yolunu sabit varsaymak | CI'da yok; diskte ara / resmî kurulum |
| Depoya `scripts/trsub/bin/` (lapse/alass) koymak | `.gitignore`'da, CI indiriyor |

---

## 9. Bilinen sınırlar — dürüstçe

- **Gerçek mpv.net penceresinde ve Windows EXE'sinde test YAPILMADI.** Bu
  ortamda (Linux sandbox) Windows ikilisi çalıştırılamıyor. EXE CI'da derleniyor,
  NSIS kurulum/kaldırma duman testi CI'da geçiyor, ama **ekranda gözle**
  doğrulanmadı.
- **Altyazı eşitleme motorları** (`lapse`, `alass`) depoda yok; CI indiriyor.
  Bu yüzden sandbox'ta ↻ butonuna sol tık "Eşitleme motoru bulunamadı" uyarısı
  veriyor — bu **beklenen** davranış, hata değil.
- **Ağ testleri** sandbox'ta TLS EOF alıyor (turkcealtyazi, subdl, cinemeta).
  Sağlayıcı kodunun ağ yolu gerçek makinede test edilmeli.
- **Kullanıcının gördüğü ekran görüntüsü** 1568×882; geometri testleri bu
  çözünürlükte ve 1280×720 / 1920×1080'de yapıldı.

### Sonraki adım (öncelik sırası)

1. **Kullanıcıya kurdur ve ekran görüntüsü iste** — ↻ ikonu görünüyor mu,
   sağ tık paneli açılıyor mu, çeviri butonu menüyü açıyor mu.
2. Ekran görüntüsü gelirse, `tests/uosc_render_check.py`'nin çıktısıyla
   karşılaştır (ikon sırası birebir eşleşmeli).
3. Gerçek makinede `mpv --version` / `mpv.net` sürümü ve `scripts/trsub/bin/`
   içeriğini iste (eşitleme motoru var mı).
4. thumfast kapalı geldiği için ilerleme çubuğu önizlemesi yok — kullanıcı
   isterse `script-opts/thumbfast.conf` içinde `disable=no` + `mpv_path` ayarı
   anlatılmalı.

---

## 10. Kullanıcıyla çalışma kuralları (geçmişte ihlal edildi, tekrarlamayın)

- **Plan sunma, sonuç üret.** Soru sorup beklemek yerine derle ve yayınla.
- **Sürüm notları iki dilli**: önce Türkçe, sonra İngilizce; eski sürümler
  `<details>` içinde katlanmış.
- **Neyin doğrulandığını, neyin doğrulanamadığını açıkça yaz.** "Test ettim"
  deyip gerçek pencereyi kastetme.
- **Her etkileşimli öğe gerçekten cevap vermeli.** Ölü buton, donma, açılmayan
  menü kabul edilmez.
- **Menüler yukarı açılır.**
- **Silme, ekle.**
- Kullanıcı haklı olarak sinirleniyor çünkü art arda iki sürüm bozuk çıktı.
  Bu yüzden: **iddia etmeden önce ölç** (`tests/uosc_render_check.py` bunun için
  var — uosc'yi gerçekten çalıştırıp çizimi okur).

---

## 11. Hızlı referans — kritik satırlar

```lua
-- scripts/uosc/lib/utils.lua:1041  (uosc çizim döngüsü — neden return şart)
for _, element in Elements:ipairs() do
    if element.enabled then
        local result = element:maybe('render')
        if result then ass:new_event(); ass:merge(result) end
    end
end
```

```lua
-- scripts/uosc/elements/Controls.lua:52  (shorthand kaydı)
['trsub-sync'] = 'toolbar:sync',
-- scripts/uosc/elements/Controls.lua:196  (kind == 'toolbar' dalı)
-- scripts/uosc/elements/Controls.lua:231  (bilinmeyen kind -> break, döngü biter)
```

```lua
-- scripts/trsub/main.lua
local sync_active_subtitle, undo_sync_subtitle      -- ~1754 ileri bildirim
mp.register_script_message("trsub-sync-toggle", ...) -- ~1847
mp.register_script_message("trsub-tools-open", ...)  -- ~1850
elseif val == "tools_bar" then                       -- ~2061 menü satırı
```

```ini
# script-opts/uosc.conf  — virgül YOK, sıra korunmalı
controls=menu,gap,<video,audio>subtitles,command:translate:script-message trsub-menu?...,<video>trsub-sync?Sol tik = otomatik esitle / SAG TIK = arac paneli,<video>command:undo:...?...,<has_many_audio>audio,...
```

---

## 12. Tek paragraf özet (ajanın ilk okuyacağı şey)

Bu depo mpv/mpv.net için Türkçe altyazı eklentisi. v1.2.7 yayında ve çalışıyor
iddiası testlerle destekli: uosc'yi gerçekten çalıştıran bir test, alt çubuktaki
↻ butonunun çizildiğini ve tıklandığını doğruluyor; 69 birim testi + harness
geçiyor. Görev: gerçek Windows makinesinde doğrulama al, geri bildirim gelirse
`tests/uosc_render_check.py` ile karşılaştır, yeni sürüm çıkarırken Bölüm 7'deki
yayın akışını birebir izle, Bölüm 8'deki tuzaklara düşme, Bölüm 10'daki
kurallara uy. En kritik iki teknik kural: **`render()` her zaman çizimi
döndürsün** ve **`controls=` satırında virgül olmasın**.
