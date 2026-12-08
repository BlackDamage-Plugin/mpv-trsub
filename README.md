# trsub — mpv / mpv.net için otomatik Türkçe altyazı (v1.4.0)

Film, dizi veya animeyi açtığında etkin altyazı kaynaklarını paralel sorgulamayı dener,
sonuçları **siteye göre gruplanmış** bir menüde listeler, Enter'a bastığında indirir, RAR/ZIP'i açar,
videonun yanına `<dosya adı>.tr.srt` olarak kaydeder ve **anında yükler**. Yeterince iyi eşleşme varsa
(aynı sürüm / doğru bölüm) sen hiçbir şey yapmadan otomatik indirip yükler. Sorun yaşayan kaynaklar menüde **görünür kalır**; hata satırını tıkla veya seçip Enter'a basarak ilgili ayarı aç, API anahtarını gir veya DNS/proxy çözümünü yapılandır. Servis tarafı gerçekten kapalıysa sebebi yine görünür.

```
TR Altyazı  Ballerina (2025)  · sonuçlar
▸ AltyaziDB (sonuç varsa)
➤   ...  eşleşen Türkçe altyazı
▸ The Subtitle DB (IMDb tabanlı; film / dizi / anime)
    ...  Türkçe SRT / ASS / SSA / VTT
▸ TürkçeAltyazı (sonuç varsa)
    ...  eşleşen sürümler
▸ OpenSubtitles (anahtarsız v3)
    ...  eşleşen sonuçlar
▸ YIFY Subtitles (filmler)
    ...  Türkçe altyazılar
▸ Gestdown (diziler)
    ...  Türkçe altyazılar
▸ Anizium (anime altyazısı · paket varsayılanı)
    ...  Türkçe altyazı dosyaları
▸ SubDL (API anahtarı gerekebilir)
    ...  sonuçlar
▸ SubSource (kişisel API anahtarı gerekebilir)
    ...  sonuçlar
▸ SubtitleCat (makine çevirisi olabilir [MT])
    ...
▸ SubF2M (film/dizi)
    ...  Türkçe altyazılar
▸ TVsubtitles.net (diziler)
    ...  bölüm arşivi
▸ AnimeKalesi (anime)
    ...  Türkçe anime altyazıları
Enter: indir+yükle · hata/atlanan kaynak sayıları ayrıca gösterilir
```

## Taranan siteler

| Site | Anahtar gerekir mi | Not |
|---|---|---|
| **AltyaziDB** | bu Stremio adaptöründe hayır | Film, dizi ve anime; paketlerden doğru bölüm seçimi |
| **AltyaziDB resmî API** | evet, ücretsiz ([giriş yap → Profil → "Geliştirici API"](https://altyazidb.com/index.php?do=login)) | `altyazidb` ile aynı arşiv, daha zengin kayıt: `fps`, video süresi, `PAKET` sezon paketi, AI/forced/işitme engelli bayrakları, `translator_note`. Anahtar yoksa sessizce atlanır |
| **The Subtitle DB (TSDB)** | hayır | IMDb üzerinden film/dizi/anime; insan yapımı TR SRT/ASS/SSA/VTT; API istenen atıf README ve `PROVIDER_RESEARCH.md` içinde |
| **turkcealtyazi.org** | hayır | Bazı ağlarda DNS/erişim engeli olabilir; DoH/proxy denenebilir |
| **YIFY Subtitles** | hayır | Filmler için Türkçe altyazı araması |
| **Gestdown / Addic7ed** | hayır | Dizilerde bölüm altyazısı araması |
| **Anizium** | hayır (paket varsayılanı) | Oturumsuz varsayılanla dener; 401 olursa özel `user-session` eklenebilir. Yalnız anime altyazısı; video indirmez; VTT → SRT, ASS/SSA korunur |
| **OpenSubtitles v3** | hayır | Anahtarsız arama; kişisel anahtarla REST v1 seçilebilir |
| **SubDL** | evet, ücretsiz ([anahtar](https://subdl.com/panel/api)) | Anahtar yoksa ayarlardan ekle; 401/erişim durumu gerçek yanıta göre gösterilir |
| **SubSource** | evet, kişisel ([API bilgisi](https://subsource.net/api-docs)) | Deneysel: mock testli, gerçek API araması/indirmesi henüz doğrulanmadı |
| **SubtitleCat** | hayır | Sonuçların bir bölümü makine çevirisi olabilir; `[MT]` etiketi kullanılır |
| **SubF2M** | hayır | Film/dizi altyazı arşivi; web scraper, sonuç ve indirme bağlantıları site yapısına bağlı |
| **TVsubtitles.net** | hayır | Dizi/bölüm arşivi; Türkçe kayıtlar var, bazı dosyalar eski olabilir |
| **AnimeKalesi** | hayır | Türkçe anime bölüm altyazısı sayfaları; indirici bazen HTML/modal döndürebilir |

**Erişim uyarısı (2026-12):** turkcealtyazi.org Haziran 2026'dan beri aralıklı olarak yanıt vermiyor; sağlayıcı kayıtlı kalır, site kapalıyken menüde tek satır hata gösterilip diğer kaynaklara geçilir.

**Sıradaki kaynak adayları:** hangi sitelerin daha eklenebileceği, hangilerinin öldüğü ve her biri için uygulama sırası/emek tahmini `KAYNAKLAR.md` dosyasında.
| **Yerel paket önbelleği** | — | İndirilmiş sezon paketlerinin diğer bölümleri, kaynağa tekrar gitmeden |

**Önemli:** Adapter'ın listede olması kaynağın her ağda çalıştığı veya bugün canlı doğrulandığı anlamına gelmez; site/API, bölge ve oturum durumuna bağlıdır. Anizium protokolü Cloudstream DEX'inde incelendi ve sahte HTTP testleriyle doğrulandı; bu entegrasyonun canlı API/indirme akışı burada doğrulanmadı. Anizium, kaynak Cloudstream eklentisindeki paketlenmiş varsayılan `user-session` ile kullanıcı girişi olmadan denenir; HTTP 401 alırsa kullanıcı kendi oturumunu isteğe bağlı olarak girebilir. Kaynak isteği, eklentinin kullandığı plan ve 1/2/4 sunucu seçeneklerini dener, yalnız altyazı nesnelerini çıkarır ve video URL'lerine istek yapmaz. SubSource özellikle deneysel ve yalnız mock testlidir. API anahtarları ve oturum belirteci `script-opts/trsub.conf` içinde düz metin saklanır; dosyayı paylaşmadan önce bunları sil.

**TSDB atfı:** “This product uses the TSDB API but is not endorsed by or affiliated with TSDB.” Daha ayrıntılı kaynak karşılaştırması, anahtar/limit bilgisi, örnek canlı API kontrolleri ve bilinen kırılma riskleri [`PROVIDER_RESEARCH.md`](PROVIDER_RESEARCH.md) içindedir. TSDB lookup ve örnek indirme 7 Aralık 2026'da canlı kontrol edildi; bu, tüm altyazıların doğru senkron/çeviri kalitesinde veya servisin kesintisiz olacağının garantisi değildir.

**Etkin listede olmayan adaylar:** AniSub (sunucu taşıma duyurusu), PlanetDP (altyazı listesi canlı; detail→dosya indirme henüz doğrulanmadı), Onsraman otomatik araması (REST ve RSS bot koruması/403) ve Podnapisi (bu ağda DNS/erişim engeli). Çalışır arama/indirme akışı kanıtlanmadan varsayılan sağlayıcı olarak açılmadılar.


**En son sürüm:** [v1.4.0](https://github.com/BlackDamage-Plugin/mpv-trsub/releases/tag/v1.4.0) — `mpv-trsub-setup-1.4.0.exe`.

## Kurulum (Windows / mpv.net)

1. **Python 3** kur: <https://www.python.org/downloads/> → kurulumda **"Add python.exe to PATH"** işaretle. (pip paketi gerekmez.)
2. **7-Zip** kur (RAR'lı altyazılar için): <https://7-zip.org> — WinRAR varsa o da olur.
3. **Tek tık EXE:** Başarılı Windows CI çalışması **`mpv-trsub-setup-<sürüm>.exe`** ve **`mpv-trsub-<sürüm>.zip`** üretir (ör. `mpv-trsub-setup-1.4.0.exe`). Sürüm numarası `installer/mpv-trsub.nsi` içindeki `VERSION` satırından gelir; dosya adları `tools/version.py` ile oradan üretilir. EXE kullanıcı hesabına trsub + uosc arayüzü + yardımcı oynatıcı betikleriyle tam paketi kurar; mevcut `trsub.conf` korunur, `mpv.conf` / `input.conf` / `uosc.conf` varsa `.bak` olarak yedeklenir. Güncel EXE'yi Release sayfasından indir; CI artifact'ı yalnız derleme ve kurulum/kaldırma testleri geçince yüklenir.
   Manuel kurulumda `scripts\trsub` klasörünü (içindeki `main.lua` ile birlikte) `%APPDATA%\mpv.net\scripts\` içine, `script-opts\trsub.conf` dosyasını `%APPDATA%\mpv.net\script-opts\` içine koy. Eski `scripts\trsub.lua` / `scripts\uosc.lua` shim dosyalarını kullanma; gerçek mpv bunları otomatik yüklerken çakışabilir.
   (Win+R → `%APPDATA%\mpv.net` yaz → Enter ile klasör açılır. Normal mpv için `%APPDATA%\mpv`.)
4. İstersen ayarları oynatıcı menüsünden yap: `Ctrl+T` ile altyazı menüsünü aç. Menü artık **tek ekran / 10 satır**: en iyi eşleşme, **Sonuçlar** (kaynaklara göre alt menü), **İndirilenler**, **Ayarlar ve araçlar**, **Diğer işlemler**, **Ağ / API ayarları**. **Film / dizi ara…** satırı ayrı arama ekranını açar. **Diğer işlemler** altında kaynak kontrolü ve yeniden arama bulunur; ilgili ikonun açıklaması üzerine gelince görünür. **Ağ / API ayarları** menüsünden API anahtarlarını, isteğe bağlı Anizium oturumunu, DNS-over-HTTPS ve HTTP proxy'yi düzenle. Girilen değer `script-opts/trsub.conf` dosyasına kaydedilir.
5. mpv.net'i yeniden başlatıp bir film aç. Hata/servis durumları menüde görünür kalır; çözülebilir ayarlar aynı menüden yapılır.

Linux/macOS (mpv): `scripts/trsub/` → `~/.config/mpv/scripts/`, `script-opts/trsub.conf` → `~/.config/mpv/script-opts/`. Eski tek dosyalı shim'leri (`scripts/trsub.lua`, `scripts/uosc.lua`) kullanma. RAR için `unrar` veya `7z`.

## Kullanım

| Tuş | İşlev |
|---|---|
| `Ctrl+T` | Menüyü aç/kapat (arama yapılmadıysa başlatır) |
| `Ctrl+Shift+T` | Yeniden ara |
| `Ctrl+Alt+T` | En iyi sonucu indir ve yükle |
| Menüde `↑ ↓` / `PgUp PgDn` | Gezin |
| `Enter` | Seçili altyazıyı indir + yükle; hata satırında ilgili ayarı aç |
| Fare ile hata satırına tıkla | API anahtarı / DNS / proxy düzeltme akışını aç |
| Fareyle **Film / dizi ara…** | Ayrı arama ekranında ad/yıl/bölüm ara; elle arama otomatik indirme yapmaz |
| **Alt çubuktaki ↻ senkron butonuna SAĞ TIK** | İmlecin **hemen üstünde** 7 butonlu araç şeridi açılır: 1 otomatik eşitle · 2 eşitlemeyi geri al · 3 0,5 sn geri · 4 0,5 sn ileri · 5 5 sn geri · 6 5 sn ileri · 7 yedeğe dön. Şerit tıkladığın butona göre yatay ortalanır ve **açılış anındaki yüksekliğe sabitlenir** (fareyi takip etmez, yoksa imleç butona binemez). `1`–`7` tuşları araçları çalıştırır, fareyle tıklamak da çalışır, fareyle üzerine gelince araç adı görünür; şerit dışına tıklamak veya `Esc` kapatır. Aynı butona **sol tık** = otomatik eşitle. (Klasör aç / sil şeritten kaldırıldı; ikisi de menüde durur.) |
| **Diğer işlemler → Kaynakları kontrol et** | Arama yapıp kaynak durumlarını gösterir; indirme yapmaz. İkon üzerindeki kısa açıklama fareyle görünür |
| **Diğer işlemler → Yeniden ara** | Tüm etkin kaynakları yeniden tarar; açıklama ikon üzerine gelince görünür |
| Fareyle **Ağ / API ayarları** | API anahtarlarını, Anizium oturumunu, DNS-over-HTTPS ve HTTP proxy'yi düzenle; site bağlantıları alt menüdeki ikonlardadır |
| `h` / `v` | SubDL / OpenSubtitles API anahtarını gir ve kaydet |
| **Ağ / API ayarları → Anizium** | Varsayılan oturum 401 verirse kendi `user-session` değerini gir |
| **Ağ / API ayarları → SubSource** | Kişisel SubSource API anahtarını gir; test et |
| `o` | Altyazının sayfasını tarayıcıda aç (site otomatik indirmeye izin vermezse) |
| `a` | En yüksek puanlıyı indir |
| `r` | Yeniden ara |
| `/` | Başlığı elle yaz (dosya adı bozuksa): `Ballerina 2025` veya `Severance S02E07` |
| `Esc` / `q` | Kapat |
| **Eşitleme durumu** satırı / `Alt+D` | Seçili altyazı, ses izi, `sub-delay`, pozisyon, eşitleme aşaması ve geçen süre, son sonucu gösteren ayrıntılı panel (`Tab` ile de açılır) |
| **Ayarlar ve araçlar** satırı / `Shift+Tab` | Görüntü profili, altyazı görünümü, iki altyazı (TR+EN), gece sesi, sonraki bölüm, sahne işaretleri, intro atlama, geçmiş/favori, sistem kontrolü |
| `Alt+K` | Sistem kontrolü: Python, FFmpeg, arşiv araçları, eşitleme motorları, disk alanı ve yazma izni |
| `Alt+G` | Görüntü profili menüsü (orijinal / sığdır / doldur / uzat) — W / E / C / Alt+0 aynen çalışır |
| `Alt+N` | Gece sesi aç/kapat · `Alt+Shift+N` kapat |
| `Alt+B` | Sahne işareti ekle (liste: menü > Sahne işaretleri) |
| `Alt+I` | Kayıtlı intro/jeneriği atla |
| `Alt+H` | İzleme geçmişi ve favoriler |

Varsayılan davranış: dosya açılınca otomatik arar; **puanı 45+** olan bir sonuç varsa otomatik indirip yükler, yoksa
"N altyazı bulundu · Ctrl+T ile seç" der. Zaten Türkçe altyazı (gömülü veya yanında `.tr.srt`) varsa hiç aramaz.
Bunların hepsi `trsub.conf`'tan değişir (`auto_download=ask` → her seferinde menüyü açar, `off` → sadece bildirir).

input.conf'tan farklı tuş vermek istersen:
```
Ctrl+t      script-binding trsub/menu
Ctrl+T      script-binding trsub/research
Ctrl+Alt+t  script-binding trsub/best
```
Konsoldan elle arama: `script-message trsub-search "Dune Part Two 2024"`

### Puanlama nasıl çalışıyor?
Dosya adından başlık / yıl / sezon-bölüm / kaynak (BluRay, WEB-DL…) / çözünürlük / grup çıkarılır
(`Ballerina.2025.1080p.BluRay.x264-YTS.mp4`, `Severance.S02E07…`, `[SubsPlease] Frieren - 05 (1080p).mkv`,
`Dizi/Sezon 3/03.mkv` gibi yapılar anlaşılır). Her sonuç buna göre puanlanır:
birebir sürüm adı **+60**, aynı kaynak (BluRay↔BluRay) **+15**, yanlış kaynak **−20**, aynı grup **+15**,
doğru bölüm **+25**, yanlış bölüm **−60**, fps uyumu **±8/−10**, hash eşleşmesi **+40**, makine çevirisi **−25**,
insan çevirisi siteleri küçük bonus. Yani 60+ "aynı sürüm", 45 civarı "doğru film/bölüm ama senkron garanti değil".

### Menü düzeni (v1.4 — sade arayüz)

Ana ekran yalnızca karar vermeye yarayan satırları taşır; 16 kaynağın yüzlerce sonucu
**tek bir "Sonuçlar" alt menüsünde**, kaynak kaynak gruplanmış olarak durur. Hiçbir özellik
kaldırılmadı, yalnızca yer değiştirdi.

**Toplam 8 satır** — hepsi bu. (Önceki sürüm 30+ satır açıyordu.)

| Ana menü satırı | İçinde ne var |
|---|---|
| **En iyi eşleşme** | En yüksek puanlı sonuç; Enter indirir. Sağdaki `⋯` → uyum ayrıntısı · **sıradaki sonucu dene** · sayfayı aç · kara listeye al (tek kart, dört eylem) |
| **Film / dizi ara…** | Ayrı arama ekranı (elle başlık) |
| **Sonuçlar (N)** | Kaynak başına alt menü (satırda en iyi puan) · her sonuçta indir / sayfa / **kara liste** · sonda **Kaynak durumu** (hata/atlananlar) ve **Kara liste** yönetimi |
| **Eşitleme durumu** | Seçili altyazı, aşama, motor, sonuç |
| **Ayarlar ve araçlar** | Altyazı görünümü · iki altyazı · akıllı sonraki bölüm · sistem kontrolü |
| **Diğer işlemler** | Kaynak kontrolü · yeniden ara · gömülü çıkar · kaydır · MT gizle · **HI gizle** · log · klasör |
| **Ağ / API ayarları** | 5 API anahtarı · 3 DoH seçeneği · proxy |
| **İndirilenler (N)** | Videonun yanındaki `.tr` altyazılar: seç / klasör / sil |

Ayrıca:

- **Arama paleti:** menü açıkken yazmaya başla; tüm alt menülerde (sonuçlar dahil) filtreler. `Abyss` yazınca yalnız o sürümün satırları kalır.
- **Kara liste:** bir sonucun `⋯` menüsünden *"Bu altyazıyı kara listeye al"* — o satır bir daha önerilmez (bozuk senkronlu dosyalar için). `Sonuçlar → Kara listeyi temizle` ile geri alınır; kayıt `~~/trsub_extras.json` içindedir.
- **Kararlı satır kimlikleri:** menü yenilendiğinde satır anahtarları kaymaz; tıklanan satır her zaman aynı altyazıyı indirir.
- **Ölü tıklama yok:** geçersizleşmiş bir satıra tıklanırsa sessiz kalmaz, uyarı gösterir.
- **Kara liste yönetimi:** `Sonuçlar → Kara liste (N)` altında her girdi kaynağı ve dosya adıyla listelenir; tek tek geri alınır ya da tümü temizlenir.
- **HI filtresi:** `Diğer işlemler → HI altyazıları gizle` (varsayılan `hide_hi=no`). MT filtresiyle aynı mantık; gizli sonuçlar "en iyi eşleşme" seçiminden de düşer.

### Akıllı davranışlar (isteğe bağlı)

| Ayar | Varsayılan | Ne yapar |
|---|---|---|
| `auto_sync_below` | `0` (kapalı) | İndirilen altyazının puanı bu eşiğin altındaysa indirmeden hemen sonra otomatik eşitler (LAPSE/alass). Örn. `60` |
| `auto_upgrade` | `no` | Aynı film için daha önce indirilenden **belirgin** daha iyi sonuç çıkarsa otomatik indirir (Bazarr'ın "upgrade" mantığı). Yeni dosya farklı adla yazılır, mevcut silinmez |
| `auto_upgrade_margin` | `10` | "Daha iyi" sayılmak için gereken puan farkı |
| `hide_hi` | `no` | HI (işitme engelli) sonuçlarını baştan gizli tut |

Puan hafızası `~~/trsub_extras.json → scores` içinde dosya bazında tutulur; yükseltme karşılaştırması buradan yapılır.

> Kapsamlı iç denetim raporu: **`AUDIT.md`** (bulunan hatalar, düzeltmeler, doğrulanamayanlar ve test matrisi).

### Yeni paneller (Ayarlar ve araçlar)

Hepsi ana ekranı kalabalıklaştırmadan kendi alt menüsünde durur:

| Grup | Ne yapar |
|---|---|
| **Görüntü profili** | Orijinal / Sığdır / Doldur / Uzat. Tek yerden seçilir; eski `W` (kırp), `E` (uzat), `C` (otomatik siyah bar) ve `Alt+0` (sıfırla) tuşları aynen çalışır |
| **Altyazı görünümü** | Boyut, kenarlık, konum, renk paleti, "anime ASS stillerini koru", geçici gizleme. Hiçbiri `mpv.conf` dosyanı değiştirmez (oturumluk) |
| **İki altyazı aynı anda** | TR altta · EN üstte (`secondary-sid`). İz seçimi, konum takası, tek tuşla kapatma |
| **Gece sesi ve diyalog** | Hafif / orta / güçlü dinamik sıkıştırma + diyalog netleştirme; "Kapalı" seçeneği orijinal sese döndürür |
| **Akıllı sonraki bölüm** | Klasördeki **en yakın sonraki** bölümü bulur (S01E01 → S01E02), elle açar; `next_episode_auto=yes` ile bölüm sonunda geri sayıp otomatik geçer (iptal: `script-message trsub-next-cancel`) |
| **Sahne işaretleri** | O anki zamanı kaydet, listeden tek tıkla atla, sil |
| **İntro / jenerik atlama** | Başlangıç-bitişi işaretle ya da bölüm (chapter) başlıklarından çıkar; `intro_skip_auto=yes` ile her oynatmada otomatik atla |
| **İzleme geçmişi ve favoriler** | Son 40 dosya, favoriler ve **kaldığın yerden devam** satırı (`~~/trsub_extras.json`) |
| **Sistem kontrolü** | Yedi satırlık denetim; her uyarı ne yapılacağını söyler. Komut satırından: `python trsub.py syscheck --media "film.mkv"` |

Ayrıca her sonuç satırında **uyum etiketi** görünür: `sürüm aynı · bölüm aynı (güçlü)` gibi. Bu bir
**tahmindir, senkron garantisi değildir** — yanlış çıkan senkronda `Alt+S` ile eşitle veya `n` ile sıradaki sonucu dene.
İndirilen altyazı asla var olan dosyanın üstüne yazılmaz; aynı içerik gelirse yeniden yazılmaz.

## Sorun giderme

- **"Python bulunamadı"** → python.org'dan kur, PATH'e ekle; ya da `trsub.conf`'a `python_path=C:\...\python.exe` yaz.
- **Her aramada siyah konsol penceresi açılıp kapanıyor** → `python_path=pythonw`.
- **Bir sağlayıcıda "DNS çözülemedi"** → hata satırına tıkla/Enter ve `cloudflare` veya `google` DoH seç (varsayılan Cloudflare); `d` kısayolu da açar. Bu uygulama içi çözüm OS DNS'ini değiştirmez. Hâlâ erişilemiyorsa `p` ile HTTP proxy gir veya sistem DNS'ini `1.1.1.1` / `8.8.8.8` yap.
- **"Cloudflare doğrulaması"** → o siteyi tarayıcıda bir kez aç, ya da menüde `o` ile sayfayı aç ve elle indir.
- **"RAR açılamadı"** → 7-Zip kur.
- **Bir site hep 0 sonuç veriyor** → site HTML'ini değiştirmiş olabilir; `python "%APPDATA%\mpv.net\scripts\trsub\backend\trsub.py" selftest`
  ve `… search "dosya adı"` komutlarıyla test et, `%APPDATA%\mpv.net\trsub.log`'a bak. İlgili sağlayıcı dosyası tek başına düzeltilebilir.
- Komut satırından deneme:
  ```
  python trsub.py search "Ballerina.2025.1080p.BluRay.x264.AAC5.1-[YTS.MX].mp4"
  python trsub.py search "Severance.S02E07.mkv" --providers turkcealtyazi,subdl --get 1 --dest .
  python trsub.py parse "[Erai-raws] Kimetsu no Yaiba S2 - 03 [1080p].mkv"
  ```

## Yeni site ekleme

`backend/providers/` altına bir dosya koy, `providers/__init__.py`'deki `ALL` listesine adını ekle, `trsub.conf`'taki `providers=`'a yaz:

```python
NAME = "newsource"; LABEL = "YeniKaynak"

def search(http, q, cfg):          # q.title, q.year, q.season, q.episode, q.is_anime, q.release …
    html = http.get_text("https://.../ara?q=" + urllib.parse.quote_plus(q.title))
    return [{"provider": NAME, "id": "...", "release": "...", "url": "...indirme linki...",
             "page": "...sayfa...", "author": "", "fps": None, "hi": False, "machine": False,
             "pack": True, "season": q.season, "episode": None}]   # pack=True → arşivden doğru bölüm seçilir

def download(http, item, cfg):
    r = http.get(item["url"]); return r.body, r.filename   # zip/rar/srt fark etmez
```

## Dağıtım / lisans notu

`mpv-trsub-<sürüm>.zip` (depoda sabit adlı `mpv-trsub.zip` kopyası da var) güncel kaynak ve kurulum dosyalarını içerir; içindeki `BUILD-MANIFEST.sha256` dosyası her dosyanın SHA-256 özetini verir. ZIP kendi CRC/manifest kontrolüyle `python tools/package.py` komutuyla yeniden üretilebilir. ZIP, derlenmiş Windows EXE değildir; EXE yalnızca başarılı Windows CI çalışmasından sonra artifact olur. Paketlenen uosc 5.13.0 için LGPL-2.1 lisans kopyası ve upstream bağlantısı `THIRD_PARTY_NOTICES.md` / `licenses/` altındadır.

## Dosyalar

```
scripts/trsub/main.lua                 mpv tarafı: klasör tabanlı otomatik yükleyici ve menü
scripts/uosc/main.lua                  uosc klasör tabanlı otomatik yükleyici
scripts/trsub/backend/trsub.py         Python giriş noktası (mpv modu + komut satırı + selftest)
scripts/trsub/backend/core.py          HTTP, dosya adı çözümleme, puanlama, arşiv açma, kaydetme
scripts/trsub/backend/providers/*.py   her site için ayrı modül
script-opts/trsub.conf                 ayarlar
tests/harness.py                       mpv olmadan tüm akışı çalıştıran test (lupa gerekir)
```
Sadece Python standart kütüphanesi kullanılır; hiçbir pip paketi gerekmez.
