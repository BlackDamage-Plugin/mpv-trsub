# trsub — Tam Denetim Raporu (2026-12-08)

Kapsam: `main.lua` (4.817 satır) · backend (10.490 satır Python, 16 sağlayıcı) · menüler/tuşlar · kurulum/CI dosyaları · dokümanlar.
Yöntem: otomatik sözleşme testleri + gerçek koşum (lupa/harness) + statik tarama. **Her bulgu düzeltildi veya gerekçesiyle belgelendi.**

---

## 1. Bu denetimde bulunan ve düzeltilen GERÇEK hatalar

| # | Hata | Etki | Düzeltme |
|---|---|---|---|
| 1 | **`trsub-image` (Alt+G, Görüntü profili) menüsünde `callback` yoktu** | uosc callback'siz menüde tıklamayı hiçbir yere göndermez → dört profil satırı + otomatik kırp **tamamen ölüydü** | `callback = { SCRIPT_NAME, "uosc-cb" }` eklendi; satırlar `handle_extras_activation`'a düşüyor |
| 2 | **`trsub-history` (Alt+H, İzleme geçmişi) menüsünde de `callback` yoktu** | "Kaldığın yerden devam", favori ekle/çıkar, geçmişten aç — hepsi sessizce ölüydü | Aynı düzeltme |
| 3 | **Aynı handler `S.pane = "settings"` bırakıyordu** | Geçmiş menüsü kapandıktan sonra açılan ana menü "ayarlar" panelinde açılıyordu | Pane değişikliği kaldırıldı |
| 4 | **Yerel altyazı satır anahtarı sıra numarasıydı** (`local_1`…) | Dosya sırası değişince tıklama yanlış altyazıyı seçebilir/silebilirdi | `local_<yol hash'i>` (kararlı) |
| 5 | **Kara liste satırları sıra numarasıyla siliniyordu** (`bl_1`…) | İki hızlı tıklamada yanlış kayıt silinebilirdi | `bl_<anahtar hash'i>` + anahtarla silme |
| 6 | **Zip arşivi boyut sınırı yoktu** | Şişirilmiş (zip bomb) arşiv belleği tüketebilirdi | Üye başına 60 MB, toplam 200 MB sınırı (`archive_entry_allowed`) |
| 7 | **Puan hafızası sınırsız büyüyordu** | `trsub_extras.json` yıllar içinde şişerdi | 300 dosyada harita sıfırlanıyor |
| 8 | **Sonuçsuz durumda başlık "Sonuçlar (0)"** | Kullanıcıya "0 sonuç" demek yerine kaynak durumu gösteriliyordu | Başlık "Kaynaklar" + "sonuç yok · kaynak durumu" |
| 9 | `sync.py` ve `core.py`'de `with`siz `open()` çağrıları | Dosya tanıtıcısı sızıntısı / ResourceWarning | Hepsi `with open(...)` |
| 10 | Ölü kod: `night_audio_items`, `bookmark_items`, `intro_items`, `set_sub_appearance` | Kafa karışıklığı (davranış etkisi yok) | `TASKS.md`'ye temizlik adayı olarak yazıldı |
| 11 | **`resync_subtitle` (0,5 sn kaydır) izi kaldırdıktan sonra `load_sub` ile yeniden ekliyordu**; iz listesi henüz tazelenmemişse `load_sub` "zaten yüklü" sanıp yalnız `sid` atıyor → altyazı ekranda kaybolabiliyordu | Kaydırma sonrası altyazı görünmeyebilir | Kaldırma sonrası ekleme garanti ediliyor: `load_sub` eklemediyse açıkça `sub-add` |
| 12 | **Eşik altı otomatik eşitleme 1,5 sn sonra çalışıyordu ama dosya değişmiş olabilirdi** | Kullanıcı 1,5 sn içinde başka video açarsa yanlış dosyanın altyazısı eşitlenir | Zamanlayıcı `S.gen` (nesil) kontrolü yapıyor |

> 1–3 numaralı hatalar **hiçbir testte görünmüyordu**, çünkü o menüler hiç test edilmiyordu. Artık `tests/test_audit_contracts.py` bunları hem kaynaktan hem çalışırken yakalıyor: callback'i tekrar kaldırıp denedim, iki test de kırmızıya döndü.

## 2. Denetlenen alanlar ve sonuç

| Alan | Yöntem | Sonuç |
|---|---|---|
| Menü satırları / `⋯` eylemleri | Her satır ve eylem çağrıldı (lupa + sahte mpv) | **He psi tepki veriyor**; geçersiz satır artık sessiz kalmıyor (OSD) |
| uosc menü sözleşmesi | Açılan her menü için `callback` var mı (çalışırken + kaynakta) | 6 menü tipi: hepsi callback'li |
| Lua 5.1 uyumu | `goto`, `//`, integer bölme, ileri bildirim taraması | Temiz |
| Çift tanım | Aynı isimle iki fonksiyon / iki `register_script_message` / iki tuş adı | **Yok** |
| Kapsam (nil value) hataları | Kaynak taraması + 148 senaryoluk menü koşumu | Yok |
| Çöp girdi dayanıklılığı | `uosc-cb`, `uosc-search-cb`, `uosc-setting-cb`'ye 20 hatalı/eksik mesaj | **Çökme yok**, hepsi anlamlı OSD |
| Kaynak durumu / kara liste | Gerçek akış: kara listeye al → listeden düş → geri al | Çalışıyor (yeni test) |
| HI/MT filtreleri | Filtre açıkken satırlar ve "en iyi eşleşme" | Doğru kayıyor |
| ASS yedeği (uosc yok) | 3 senaryo render | Çökme yok, `nil` sızıntısı yok |
| 16 sağlayıcı arayüzü | `NAME/LABEL/search/download` imzaları | Birebir uyumlu |
| 16 sağlayıcı + ağ yok | Film/dizi/anime sorgusu, sahte http | **Hiçbiri çökmüyor** (ProviderError/SkipProvider veya boş liste) |
| Lua ↔ Python sağlayıcı listeleri | `LABELS/ACTIVE_PROVIDERS/PROVIDER_SITES/DEFAULT` vs `providers.ALL` | 16/16 birebir |
| Ayar anahtarları | `o.*` kullanımı vs `trsub.conf` | 44/44 — belgelenmemiş/ölü ayar yok |
| Kısayol/mesaj bağları | `input.conf` + `uosc.conf` → `register_script_message` | 6/6 kayıtlı; `input.conf`'ta çift tuş yok |
| Alt çubuk / uosc kontrolleri | `tests/harness.py` | 31 kontrol geçerli, çift menü yok, tuş sızıntısı yok |
| Arşiv açma | zip yolu + sınırlar | Normal zip çalışıyor, aşırı boyut atlanıyor |
| Yazma koruması | Var olan altyazının üzerine yazmama | Testlerle kilitli |
| Python derlemesi | `compileall` | Temiz |
| CLI | `parse`, `providers` | Çalışıyor |
| CI/YAML | `tests/test_version_naming.py` (PyYAML ile) | Geçiyor |

**Test durumu: 169 test, 167 geçti, 2 atlandı** (ikisi de gerçek internet isteyen `TRSUB_ONLINE=1` testi) + `harness.py` uçtan uca yeşil.

## 2b. İkinci tur: "mutlu yol" ilk kez uçtan uca doğrulandı

Önceki testler indirmeyi hep **başarısız** yola sokuyordu (`file:///does-not-exist`). Yani "indirme gerçekten çalışıyor mu" sorusu testlerle kanıtlanmamıştı. `tests/test_end_to_end_download.py` gerçek bir önbellek paketi + gerçek backend ile şunları doğruluyor:

| Test | Ne kanıtlıyor |
|---|---|
| `test_search_download_and_load` | arama → backend indirme → dosya **videonun yanına** `<video>.tr.srt` adıyla yazılıyor → mpv'ye `sub-add ... select ... tr` gidiyor → başarı OSD'si → **puan hafızası** `trsub_extras.json`'a yazılıyor → menüde **İndirilenler (1)** satırı çıkıyor |
| `test_existing_file_is_not_overwritten` | Var olan altyazının içeriği bozulmuyor; yeni dosya farklı adla yazılıyor |
| `test_auto_upgrade_between_candidates` | Zayıf aday (49 puan) indirildikten sonra daha iyi aday (97 puan) **gerçekten** otomatik yükseltiliyor (OSD + diske yazma doğrulandı) |
| `test_auto_sync_below_threshold_does_not_crash` | Eşik altı puan otomatik eşitlemeyi tetikliyor, çökme yok |
| `tests/test_sync_undo.py` (3 test) | Alt+Z geri alma: `sub-remove`, `sid` geri seçimi, `sub-delay` eski değeri, `.synced` dosyasının silinmesi, orijinalin korunması; kaydırma sonrası satırların gerçekten 0,5 sn kayması ve izin yeniden eklenmesi; durum yoksa sessiz kalmaması |

Bu turda **11 ve 12 numaralı gerçek hatalar** bu testler yazılırken ortaya çıktı.

## 3. Doğrulanamayanlar (dürüst sınır)

| Konu | Neden |
|---|---|
| Gerçek Windows + mpv.net 7.1.2 / libmpv 0.41 | Bu ortamda GUI yok; her şey sahte mpv (harness) ile koşuyor |
| Canlı sağlayıcılar (OpenSubtitles, SubDL, SubSource, Anizium…) | Sandbox yalnız github/npm/pypi'ye çıkış veriyor; `selftest` tüm sitelerde SSL hatası verdi = ağ kısıtı |
| RAR/7z açma | Sandbox'ta 7-Zip/unrar yok |
| Kurulum EXE'si (NSIS) | Derleme burada yapılamıyor; repodaki zip eski sürüm |
| Gerçek Lua 5.1 yorumlayıcısı | lupa = LuaJIT 2.1 (5.1 sözdizimi); `goto` gibi 5.2 kaçakları taranıp yasaklandı ama son söz mpv'nin |

## 4. Sıradaki mantıklı adım

Sürümü **1.4.0**'a çıkarıp CI'dan `mpv-trsub-setup-1.4.0.exe` + zip üretmek; Windows'ta kurup menüyü, Alt+G / Alt+H menülerini ve bir indirme akışını gözle doğrulamak. Böylece yukarıdaki "doğrulanamayanlar" listesinin ilk iki satırı da kapanır.
