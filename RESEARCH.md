# trsub — Araştırma Notları

> **Arşiv notu (2026-12-07):** Bu dosyanın site durumu, eski provider kodu ve canlı test sonuçları önceki tarihlere aittir; bugünkü erişilebilirlik iddiası değildir. `anisub`, `planetdp`, `onsraman`, `podnapisi` adapter'ları kaldırılmıştır. Güncel aktif kaynaklar: `cache`, `altyazidb`, `opensubtitles`, `turkcealtyazi`, `subdl`, `subsource`, `subtitlecat` (`README.md`). SubSource entegrasyonu mock testli, canlı doğrulanmamıştır.

Bu belge projeye başlarken yapılan tüm araştırmayı, bulunan uç noktaları, HTML yapı varsayımlarını ve referans projeleri toplar.
"Doğrulandı" = canlı yanıt görüldü; "varsayım" = referans kod/sahte HTML'e dayanıyor, canlı doğrulanmadı.

Tarih: 2026-12-07

---

## 1. Tetikleyici istek: Ballerina (2025) Türkçe altyazı

Kullanıcının dosyası: `Ballerina.2025.1080p.BluRay.x264.AAC5.1-[YTS.MX]` (23.976 fps).

| Kaynak | Bulgu |
|---|---|
| Onsraman blog yazısı #90 — `https://onsraman.wordpress.com/2025/07/01/90-ballerina-2025-turkce-altyazi-ceviri-onsraman/` | Çevirmenin kendi yazısı; **3 ayrı senkron**: 1080p BluRay (YTS, 23.98 fps), 4K REMUX, WEBRip. Her biri OneDrive `.rar`. BluRay YTS linki: `https://1drv.ms/u/c/2c44a71153b508ee/EfrHkjcTzhtFtsLm_DLffhIBiLH7nCQknV-GrbPCXVn8WA?e=BGnbwz`. Yazıda "başka siteye yüklemeyin" ricası var. |
| subf2m.co — `/subtitles/from-the-world-of-john-wick-ballerina-2025` | "acnog" kullanıcısı YTS BluRay için Onsraman çevirisini yüklemiş. |
| opensubtitles.org — `/tr/subtitles/13174122/ballerina-tr` | AMZN WEB-DL senkronlu Türkçe; site Türkiye'de erişime kapalı. Türkçe liste: `/en/search/sublanguageid-tur/idmovie-1221690` |
| subtitlecat.com — `index.php?search=ballerina+2025` → `/subs/1129/Ballerina.2025.2160p.AMZN.WEB-DL.DDP5.1.HDR.H.html` | Makine çevirisi; `…-tr.srt` doğrudan link. |
| turkcealtyazi.org — `find.php?find=ballerina+2025&cat=sub` → `/mov/7181546/ballerina.html` | Film sayfası var (IMDb tt7181546). Markdown dönüştürücüde altyazı satırları görünmedi (JS ya da dönüştürücü kaybı) — **ham HTML ile doğrulanmalı**. |

Sonuç: kullanıcıya Onsraman BluRay linki + diğer iki senkron verildi.

## 2. Türkçe altyazı kaynakları envanteri

| Site | Tür | Erişim (TR) | Otomasyon yolu | Durum |
|---|---|---|---|---|
| turkcealtyazi.org | En büyük TR arşiv, insan çevirisi | **BTK engelli** (DNS) | HTML kazıma (referans: bilketay/subTR, gorlev/turkcealtyaziorg-stremio-addon) | sağlayıcı yazıldı (varsayım) |
| planetdp.org | Eski DivXPlanet ekibi | açık | HTML kazıma (referans: ztancankiri/planetdp-subtitle-downloader, emreuenal/service.subtitles.planetdp) | sağlayıcı yazıldı (varsayım) |
| subdl.com | Çok dilli, TR çevirmenler de yüklüyor | açık | **Resmî API v1** (ücretsiz anahtar) | sağlayıcı yazıldı (belgeye göre) |
| opensubtitles.com (.org engelli) | Çok dilli | .com açık, .org engelli | **Resmî REST API v1** (ücretsiz anahtar + hesap) | sağlayıcı yazıldı |
| Onsraman (onsraman.wordpress.com) | Tek çevirmen, çok kaliteli, release başına senkron | açık (OneDrive da açık) | WordPress.com public REST (anahtarsız) + OneDrive direkt indirme | sağlayıcı yazıldı; OneDrive indirme test edilemedi |
| podnapisi.net | Çok dilli | zaman zaman DNS sorunu | Eski XML arama uç noktası | sağlayıcı yazıldı |
| subtitlecat.com | Makine çevirisi | açık | HTML kazıma, doğrudan `.srt` | sağlayıcı yazıldı (`machine=True`) |
| subf2m.co / subscene mirası | İnsan çevirileri (Onsraman'ın kopyaları dahil) | açık | Cloudflare ağır; otomasyon zor | **eklenmedi** (P2 aday) |
| subsource.net | Subscene halefi | açık | `api.subsource.net` — belgeye ulaşılamadı | **eklenmedi** (T-21) |
| anisub.co | Anime fansub, **batch paketler** | site kapalı | — | **eklenmedi**: ana sayfa sadece "OpenAnime sunucularına taşınıyoruz" diyor |
| türkanime / animecix vb. | Gömülü video oynatıcı, ayrı altyazı dosyası sunmuyor | — | — | kapsam dışı |

## 3. Uç nokta ve yapı ayrıntıları (sağlayıcı başına)

### 3.1 turkcealtyazi.org (varsayım — canlı doğrulanmadı)
- İstek başlıkları: Chrome UA, `Accept-Language: tr-TR,tr;q=0.9`, `Referer: https://turkcealtyazi.org/`.
- Arama: `GET /find.php?find=<başlık+yıl>&cat=sub`. Tek eşleşmede doğrudan `/mov/<imdb rakamları>/<slug>.html` adresine yönlendirir; çoklu sonuçta listedeki ilk `/mov/` linki seçilir (başlık+yıl benzerliğine göre).
- Film sayfasında altyazı listesi `.altyazi-list-wrapper` içinde; her satır:
  - `/sub/<id>/<slug>.html` (altyazı sayfası — ilk sütun, satır segmenti bu linkten başlatılır)
  - dil: `flagtr` sınıfı (Türkçe filtresi)
  - fps: `.alfps`
  - indirme sayısı: `.alindirme`
  - kaynak/sürüm: `.ripdiv` (BluRay/WEB-DL…) + satır metnindeki release adı
  - çevirmen: `/cevirmen/` bağlantısı
  - dizi: `.alcd` → `"<b>2</b> . Sezon <b>7</b>. Bölüm"` veya `"Paket"` (sezon paketi)
- İndirme: `/sub/<id>/` sayfasındaki `form action="/ind"` içindeki gizli alanlar `idid`, `altid`, `sidid` → `POST /ind` (form-urlencoded, Referer sub sayfası) → ZIP (nadiren RAR).
- Bilinen tuzaklar: Cloudflare ara sıra; `find.php` boş arama için ana sayfaya düşer; başlık Türkçe isimle listelenebilir (`title_matches` gevşek).

### 3.2 planetdp.org (varsayım)
- Arama: `GET /movie/search/?title=<başlık>`; sonuç sayfası `#subtable` tablosu.
- Satır çiftleri: ilk satır `/subtitle/<slug>-<id>/` linki, `span[itemprop=subtitleLanguage]` (Türkçe), `td.t-content3` fps; ikinci satır "Sürüm: a / b" (release listesi).
- İndirme: altyazı sayfasında `name="_token"`, `rel-id`, `rel-tag` → `POST /subtitle/download` (`_token, _method=POST, subtitle_id, uniquekey, filepath=`) → ZIP.

### 3.3 SubDL (belgelenmiş)
- `GET https://api.subdl.com/api/v1/subtitles?api_key=…&languages=TR&subs_per_page=30&releases=1&type=movie|tv&year=&film_name=[&season_number=&episode_number=]`
- Yanıt `subtitles[]`: `release_name, url, author, season, episode, fps, hi, full_season, releases[], subtitlePage, language`.
- Dosya: `https://dl.subdl.com<url>` (ZIP). Dil listesi: `https://subdl.com/api-files/language_list.json`. API v2 belgesi: `https://subdl.com/developers`.
- Site tarafı: altyazı sayfası `/subtitle/sd<id>/<slug>/turkish`, "Quick Download" → `https://dl.subdl.com/subtitle/<a>-<b>.zip?t=v1.<ts>.<imza>` (imzalı, API'den gelen `url` tercih edilir).
- Anahtar: üye ol → `https://subdl.com/panel/api`.

### 3.4 OpenSubtitles.com REST API v1
- Başlıklar: `Api-Key`, `User-Agent: trsub v1.0`, `Content-Type: application/json`.
- Arama: `GET https://api.opensubtitles.com/api/v1/subtitles?languages=tr&order_by=download_count&query=<başlık>&type=movie|episode&year=[&season_number&episode_number][&moviehash=<64bit hash>]`
  - `attributes.moviehash_match` → `hash_match` (+40 puan). `attributes.release`, `fps`, `hearing_impaired`, `machine_translated`, `download_count`, `uploader.name`, `files[0].file_id`, `feature_details.season_number/episode_number/year`.
- İndirme: `POST /login {username,password}` → `token` (yerel önbellek, 24 s) → `POST /download {file_id}` (Bearer) → `link` (SRT). Ücretsiz hesapta günde 20 indirme.
- Hash: OpenSubtitles klasik 64-bit (dosya boyutu + ilk/son 64 KB) — `core.os_hash`.

### 3.5 Podnapisi
- `GET https://www.podnapisi.net/subtitles/search/old?sXML=1&sL=tr&sK=<başlık>[&sY=yıl][&sTS=sezon&sTE=bölüm]` → XML `<subtitle>`: `pid, title, year, release(s), fps, downloads, flags(hi), uploaderName`.
- İndirme: `https://www.podnapisi.net/subtitles/<pid>/download?container=zip`.

### 3.6 Onsraman (doğrulandı: REST araması çalışıyor)
- `GET https://public-api.wordpress.com/rest/v1.1/sites/onsraman.wordpress.com/posts/?search=<başlık>&number=5&fields=title,URL,date,content`
- Başlık biçimi: `"90: Ballerina (2025) Türkçe Altyazı (Çeviri: Onsraman)"` → numara atılır, başlık+yıl ayrıştırılır.
- İçerikte her indirme bağlantısı `https://1drv.ms/u/c/<id>/<token>?e=…`; etiket = bağlantıdan önceki en yakın `.rar/.zip` dosya adı tokeni (`_label_before`), örn. `Ballerina.2025.1080p.BluRay.x264.AAC5.1-[YTS.MX].rar`. Senkron notları (fps, kaynak) etiketten çıkar.
- OneDrive direkt indirme: `https://api.onedrive.com/v1.0/shares/u!<base64url(paylaşım linki)>/root/content` (`core.onedrive_direct`). Sandbox'tan 1drv.ms'e SSL hatası alındı → **canlı test yok**. Başarısızsa `browser_only=True`.
- Etik: yazar yeniden yüklemeyi istemiyor; eklenti yalnızca kullanıcının yerel diskine indirir.

### 3.7 SubtitleCat (doğrulandı: sayfa yapısı görüldü)
- `GET https://www.subtitlecat.com/index.php?search=<başlık+yıl>` → tablo: `/subs/<id>/<release>.html`, "translated from X", boyut, indirme sayısı, dil sayısı.
- Detay sayfasında dil başına link: `https://www.subtitlecat.com/subs/<id>/<release>-tr.srt`. Hepsi makine çevirisi → `machine=True` (−25) ve menüde `[MT]`.

### 3.8 Yerel paket önbelleği
- Her paket indirmesi `trsub_cache/packs/<sağlayıcı>-<id>/` altına açılır; `meta.json = {title, season, provider, provider_label, source_release, files[]}`.
- `cache.search`: başlık benzerliği + sezon eşleşmesi → bölüm dosyalarını `episode_in_name` ile eşler → `pack_cached` sonuçlar (+20 bonus). Harness'ta `Sousou.no.Frieren.S01E06` cache'ten 45 puanla otomatik yüklendi.

## 4. Referans projeler (GitHub, kod okundu)

| Repo | Ne alındı |
|---|---|
| `bilketay/subTR` | turkcealtyazi arama → film sayfası → `/sub/` → `POST /ind` akışı; `idid/altid/sidid` alan adları; `Accept-Language` gerekliliği |
| `gorlev/turkcealtyaziorg-stremio-addon` | `find.php?cat=sub` yönlendirme davranışı, satır sınıfları (`alfps`, `alindirme`, `alcd`, `ripdiv`, `flagtr`), IMDb id → `/mov/<rakamlar>/` |
| `ztancankiri/planetdp-subtitle-downloader` | `/movie/search/?title=`, `#subtable`, `_token` ile `POST /subtitle/download` |
| `emreuenal/service.subtitles.planetdp` (Kodi) | Satır çifti yapısı ("Sürüm:" satırı), `itemprop=subtitleLanguage`, `t-content3` fps |
| mpv `autosub`/`autoload` betikleri (genel bilgi) | `mp.command_native_async` ile subprocess, `sub-add … select`, `~~home/` yol genişletme, `mp.options` kullanımı |

## 5. Dosya adı ayrıştırma kuralları (core.parse_media)

- Yıl: `(19[2-9]\d|20[0-4]\d)` sınır kontrolüyle; başlıkta birden fazla yıl varsa sonuncusu (dizi adı yıl içerebilir).
- Sezon/bölüm: `S01E05`, `S01E05E06`, `1x05`, `Season 1 Episode 5`, `Sezon 1 Bölüm 5`, `S01` (paket), `E05`/`Ep05` (klasörden sezon).
- Anime: `[Grup] Başlık - 05 (1080p) [hash]`, `Başlık S2 - 03`, mutlak bölüm → `abs_episode`; bilinen gruplar (`SubsPlease, Erai-raws, Judas, EMBER, ASW, HorribleSubs…`) → `is_anime=True`.
- Genel adlar (`video.mkv`, `03.mkv`, `Bölüm 5.mkv`) → klasör adından başlık/sezon; mpv `media-title` yedeği; URL'lerde yalnız başlık.
- Kaynak ailesi: bluray(bdrip/brrip/bdremux), webdl, webrip, hdtv, dvd, cam/ts; grup: son `-GRUP` veya `[GRUP]`; çözünürlük 480p…2160p/4K; kodek x264/x265/h264/h265/av1.
- Kullanıcı `/` ile elle başlık girince `title_override` → `"Başlık 2025"` ya da `"Başlık S02E07"` yeniden ayrıştırılır.

## 6. Puan örnekleri (son ayar)

Ballerina 2025 BluRay 1080p YTS 23.976: TA birebir fps BluRay 45 · TA 25fps 6 · PDP birebir sürüm 74 · Onsraman BluRay 68 / WEBRip 37 / REMUX 23 · SubDL birebir 72 / SUBDL_AI −2 · OpenSubtitles hash 99 · Podnapisi birebir 76 / yanlış yıl −4 · SubtitleCat −27.
Severance S02E07: TA S2E7 61 · TA sezon paketi 42. Harness: önbellek E06 45.

## 7. Ortam kısıtları (bu oturumda)

- Geliştirme sandbox'ı: Python 3.11.2, `lupa` 2.8 (Lua testleri için), **lua/luajit/7z/unrar yok**.
- Oturumun sonunda **dış ağ tamamen kapalıydı** (tüm HTTPS → TLS EOF, Podnapisi DNS hatası) → canlı site testleri yapılamadı; tüm sağlayıcılar sahte HTTP yanıtlarıyla test edildi.
- `1drv.ms` daha önce de SSL hatası verdi → OneDrive akışı hiç doğrulanmadı.
- Lua 5.5 `for` değişkenine atamayı reddediyor → `main.lua` Lua 5.1/LuaJIT uyumlu tutuldu (mpv LuaJIT/5.1-5.2 kullanır).
- lupa'da `package.preload` Python tarafından atanamadı → harness Lua tarafında `reg(name, mod)` ile kayıt yapıyor.

## 8. Açık sorular

1. turkcealtyazi film sayfasında altyazı listesi sunucu tarafı mı, JS ile mi geliyor? (Markdown dönüştürücü satırları göstermedi.) Ham HTML gerekli.
2. planetdp 2024+ tasarım değişikliği yaptı mı? (`#subtable` hâlâ var mı?)
3. anisub.co'nun yeni alan adı / OpenAnime altında altyazı dosyası sunup sunmayacağı.
4. Subsource API uç noktaları ve anahtar politikası.
5. SubDL API v2'nin v1'e göre farkları (v1 çalışmaya devam ediyor mu?).
