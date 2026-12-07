# trsub — mpv / mpv.net için otomatik Türkçe altyazı

Film, dizi veya animeyi açtığın anda arka planda **bütün Türkçe altyazı sitelerini aynı anda tarar**,
sonuçları **siteye göre gruplanmış** bir menüde listeler, Enter'a bastığında indirir, RAR/ZIP'i açar,
videonun yanına `<dosya adı>.tr.srt` olarak kaydeder ve **anında yükler**. Yeterince iyi eşleşme varsa
(aynı sürüm / doğru bölüm) sen hiçbir şey yapmadan otomatik indirip yükler.

```
TR Altyazı  Ballerina (2025)  · 14 sonuç
▸ TürkçeAltyazı (2)
➤   68  Ballerina  (Onsraman)  23.976fps
     6  Ballerina  25fps
▸ PlanetDP (1)
    74  Ballerina.2025.1080p.BluRay.x264.AAC5.1-[YTS.MX]  (cevirmen1)  23.976fps
▸ SubDL (2)
    72  Ballerina.2025.1080p.BluRay.x264.AAC5.1-[YTS.MX]  (onsraman)  23.976fps
    -2  Ballerina (2025) Turkish Subtitles – BluRay  (SUBDL_AI)  [MT]
▸ Onsraman (3)
    68  Ballerina.2025.1080p.BluRay.x264.AAC5.1-[YTS.MX]  · 2025-07-01
    37  Ballerina.2025.1080p.WEBRip.x264.AAC5.1-[YTS.MX]  · 2025-07-01
▸ OpenSubtitles (0)  – API anahtarı yok — opensubtitles.com/consumers (ücretsiz) …
▸ SubtitleCat (1)
   -27  Ballerina.2025.2160p.AMZN.WEB-DL.DDP5.1.HDR.H  [MT]  · makine çevirisi olabilir
Enter: indir+yükle · o: sayfayı aç · a: en iyisi · r: yeniden ara · /: elle ara · Esc: kapat
```

## Taranan siteler

| Site | Anahtar gerekir mi | Not |
|---|---|---|
| **turkcealtyazi.org** | hayır | En büyük Türkçe arşiv. Türkiye'de BTK engelli → DNS değiştir / proxy (aşağıda) |
| **planetdp.org** | hayır | Eski DivXPlanet ekibi |
| **SubDL** | evet, ücretsiz ([subdl.com/panel/api](https://subdl.com/panel/api)) | Onsraman dahil çoğu çevirmen buraya da yüklüyor |
| **OpenSubtitles.com** | evet, ücretsiz ([consumers](https://www.opensubtitles.com/consumers)) + indirme için hesap | Dosya hash'iyle birebir eşleşme bulabilir |
| **Onsraman** (blog) | hayır | BluRay / WEB / REMUX'a ayrı senkronlu çeviriler, OneDrive .rar → 7-Zip gerekir |
| **Podnapisi** | hayır | |
| **SubtitleCat** | hayır | Çoğu **makine çevirisi**; `[MT]` etiketiyle listelenir, puanı düşürülür |
| **Yerel paket önbelleği** | — | İndirdiğin sezon paketlerinin diğer bölümleri, siteye gitmeden anında |

> **anisub.co** şu an kapalı ("OpenAnime sunucularına taşınıyor"). Yeni adresi netleşince `backend/providers/anisub.py`
> olarak ~60 satırla eklenebilir (aşağıda "Yeni site ekleme"). Anime için şimdilik SubDL + turkcealtyazi + OpenSubtitles
> çalışıyor; sezon paketleri otomatik açılıp doğru bölüm seçiliyor, kalan bölümler önbelleğe alınıyor.

## Kurulum (Windows / mpv.net)

1. **Python 3** kur: <https://www.python.org/downloads/> → kurulumda **"Add python.exe to PATH"** işaretle. (pip paketi gerekmez.)
2. **7-Zip** kur (RAR'lı altyazılar için): <https://7-zip.org> — WinRAR varsa o da olur.
3. Bu klasördeki `install-windows.ps1`'e sağ tık → **Run with PowerShell**.
   Elle yapmak istersen: `scripts\trsub` klasörünü `%APPDATA%\mpv.net\scripts\` içine,
   `script-opts\trsub.conf` dosyasını `%APPDATA%\mpv.net\script-opts\` içine kopyala.
   (Win+R → `%APPDATA%\mpv.net` yaz → Enter ile klasör açılır. Normal mpv için `%APPDATA%\mpv`.)
4. `script-opts\trsub.conf`'u Not Defteri ile aç, SubDL / OpenSubtitles anahtarlarını yapıştır (isteğe bağlı ama önerilir).
5. mpv.net'i yeniden başlat, bir film aç. Sağ altta "Türkçe altyazı aranıyor… (8 site)" yazısı çıkar.

Linux/macOS (mpv): `scripts/trsub` → `~/.config/mpv/scripts/`, `script-opts/trsub.conf` → `~/.config/mpv/script-opts/`. RAR için `unrar` veya `7z`.

## Kullanım

| Tuş | İşlev |
|---|---|
| `Ctrl+T` | Menüyü aç/kapat (arama yapılmadıysa başlatır) |
| `Ctrl+Shift+T` | Yeniden ara |
| `Ctrl+Alt+T` | En iyi sonucu indir ve yükle |
| Menüde `↑ ↓` / `PgUp PgDn` | Gezin |
| `Enter` | Seçili altyazıyı indir + yükle |
| `o` | Altyazının sayfasını tarayıcıda aç (site otomatik indirmeye izin vermezse) |
| `a` | En yüksek puanlıyı indir |
| `r` | Yeniden ara |
| `/` | Başlığı elle yaz (dosya adı bozuksa): `Ballerina 2025` veya `Severance S02E07` |
| `Esc` / `q` | Kapat |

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

## Sorun giderme

- **"Python bulunamadı"** → python.org'dan kur, PATH'e ekle; ya da `trsub.conf`'a `python_path=C:\...\python.exe` yaz.
- **Her aramada siyah konsol penceresi açılıp kapanıyor** → `python_path=pythonw`.
- **turkcealtyazi "DNS çözülemedi"** → BTK engeli. Windows 11: Ayarlar → Ağ → Wi-Fi/Ethernet → DNS → Elle → `1.1.1.1` / `8.8.8.8`,
  "DNS üzerinden HTTPS: Açık". Hâlâ olmuyorsa VPN veya `trsub.conf`'a `proxy=http://127.0.0.1:PORT`.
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

## Yeni site ekleme (ör. anisub geri gelince)

`backend/providers/` altına bir dosya koy, `providers/__init__.py`'deki `ALL` listesine adını ekle, `trsub.conf`'taki `providers=`'a yaz:

```python
NAME = "anisub"; LABEL = "AniSub"

def search(http, q, cfg):          # q.title, q.year, q.season, q.episode, q.is_anime, q.release …
    html = http.get_text("https://.../ara?q=" + urllib.parse.quote_plus(q.title))
    return [{"provider": NAME, "id": "...", "release": "...", "url": "...indirme linki...",
             "page": "...sayfa...", "author": "", "fps": None, "hi": False, "machine": False,
             "pack": True, "season": q.season, "episode": None}]   # pack=True → arşivden doğru bölüm seçilir

def download(http, item, cfg):
    r = http.get(item["url"]); return r.body, r.filename   # zip/rar/srt fark etmez
```

## Dosyalar

```
scripts/trsub/main.lua                 mpv tarafı: olaylar, paralel arama, menü, indirme, sub-add
scripts/trsub/backend/trsub.py         Python giriş noktası (mpv modu + komut satırı + selftest)
scripts/trsub/backend/core.py          HTTP, dosya adı çözümleme, puanlama, arşiv açma, kaydetme
scripts/trsub/backend/providers/*.py   her site için ayrı modül
script-opts/trsub.conf                 ayarlar
tests/harness.py                       mpv olmadan tüm akışı çalıştıran test (lupa gerekir)
```
Sadece Python standart kütüphanesi kullanılır; hiçbir pip paketi gerekmez.
