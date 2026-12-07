# Altyazı sağlayıcı araştırması ve seçim notları

**Araştırma tarihi:** 7 Aralık 2026 (UTC)  
**Amaç:** mpv-trsub'da film, dizi ve özellikle anime için farklı altyazı kaynaklarını bulup, anahtar şartı ile canlı arama/dosya doğrulamasını birbirinden ayırmak. Keyless kaynaklar doğrudan kullanıcı internetinden çağrılır; CORS masaüstü Python HTTP çağrısına uygulanmaz. Servisin gerçek auth, kota, erişim şartları ve site değişiklikleri ayrıca geçerlidir.

## Kanıt seviyeleri

Bir kaynak için şu adımlar birbirinin yerine kullanılmamalı: **site/repo var → arama/liste endpoint'i çalıştı → Türkçe sonuç göründü → indirme payload'ı geldi → format/encoding ve içerik gözden geçirildi**. Bölüm/video kataloğu altyazı dosyası kaynağı kanıtı değildir. Payload text olarak gösterildiyse SRT yapısını incelemek mümkündür, fakat byte/encoding, HTTP başlığı ve uygulamanın birebir indirme zinciri ayrıca doğrulanmış sayılmaz.

## Sağlayıcıların mevcut durumu

| Kaynak | Film | Dizi | Anime | API key | Durum |
|---|---:|---:|---:|---|---|
| **The Subtitle DB (TSDB)** | ✓ | ✓ | ✓ | Yok (ID lookup) | Entegre; IMDb/TMDB ve MAL/AniList/AniDB/Kitsu ID'leri, Türkçe filtre, SRT/ASS/SSA/VTT. `ai=exclude`; insan yapımı filtrelenir. Canlı API ve SRT örnekleri aşağıda. API katalog/metadata indeksidir; her kaydın kalitesi/lisansı garanti değildir. |
| **AltyaziDB** | ✓ | ✓ | ✓ | Resmî API key ister; mevcut `altyazidb.online` Stremio addon endpoint'i keyless | Mevcut entegrasyon public addon endpoint'ini kullanıyor. Resmî `altyazidb.com/api/v1/*` API key zorunluluğu addon route'una genellenmemeli. Arama JSON'u canlı görülmüştü; addon indirme gövdesi fetch ile alınamadı. |
| **OpenSubtitles v3/Stremio** | ✓ | ✓ | Değişken | Kullanılan Stremio route keyless; resmi API app key ister | Mevcut entegrasyon korunuyor. Resmî anahtarsız indirme limiti belgede IP başına günde 5 olarak belirtilmişti; sınırsız kabul edilmemeli. |
| **TürkçeAltyazı.org (`turkcealtyazi`)** | ✓ | ✓ | Bazı içerik | Yok | Var olan scraper ve `subTR` topluluk repo'su; resmi public geliştirici API'si bulunamadı. Bazı ağlarda TLS/SSL EOF/erişim problemi gözlendi, bu site kapalı kanıtı değildir. |
| **YIFY Subtitles** | ✓ | — | — | Yok | Var olan film yedeği, sayfa kazıma. |
| **Gestdown/Addic7ed** | — | ✓ | Değişken | Yok | Var olan JSON API tabanlı dizi kaynağı. |
| **Anizium** | — | — | ✓ | Yok; default user-session, isteğe bağlı kullanıcı oturumu | Var olan anime adapter; canlı API/indirme bu araştırma turunda doğrulanmadı. Anime altyazısıdır, video kaynağı değildir. |
| **SubtitleCat** | ✓ | ✓ | Değişken | Yok | Var olan son çare scraper; bazı çıktılar makine çevirisi olabilir, düşük öncelik/`[MT]`. Bu turda örnek SRT metni geldi fakat kalite düşük bulundu. |
| **SubDL** | ✓ | ✓ | ✓ | Evet, kişisel ücretsiz key | Entegre/isteğe bağlı. Anahtar dağıtılan ikiliye gömülmez; servis şartı kişisel anahtarı ortak anahtar gibi paylaşmaya izin vermiyor. |
| **SubSource** | ✓ | ✓ | ✓ | Evet, kişisel key | Deneysel, mock testli; canlı arama/indirme doğrulanmadı. |
| **SubF2M (`subf2m`)** | ✓ | ✓ | — | Yok | Yeni scraper entegre edildi. Canlı Turkish8 liste görüldü; detail sayfası bu ortamda yalnız geri dönüş linki verdi, dosya indirme doğrulanmış değil. |
| **TVsubtitles.net (`tvsubtitles`)** | — | ✓ | — | Yok | Yeni scraper entegre edildi. Türkçe Scrubs episode metadata sayfası canlı görüldü; download endpoint'i “Wait: 1 sec” döndürdü, ZIP gövdesi henüz doğrulanmadı. |
| **AnimeKalesi (`animekalesi`)** | — | — | ✓ | Yok | Yeni anime altyazı scraper'ı eklendi. S01E01 sayfasında 29 KB Türkçe altyazı, çevirmen ve download URL'si görüldü; gerçek payload halen doğrulanmadı. Anime bölüm/video arşivi tek başına altyazı sayılmaz. |

## TSDB canlı doğrulaması ve davranışı

7 Aralık 2026'da aşağıdaki örnekler kontrol edildi:

- `Inception` (IMDb `tt1375666`) için Türkçe film sonuçları.
- `Mindhunter` S01E03 (IMDb `tt5290382`) için Türkçe SRT kayıtları.
- `Frieren: Beyond Journey's End` S01E03 (IMDb `tt22248376`) için iki Türkçe SRT sonucu; örnek release `[SubsPlease] Sousou no Frieren - 03 (1080p)`.
- Frieren örneği `/get/13015253` indirme rotasından SRT metni döndürdü.

Provider IMDb ID varsa `/v1/by-imdb/{id}`, episode için season/episode route'u; eşleşme yoksa title/year fallback kullanır. `lang=tr`, `ai=exclude`; `ai`/`ai_transcribed` işaretleri ikinci kez filtrelenir. SRT, ASS, SSA, VTT desteklenir. 429/503 sessizce “altyazı yok” yapılmaz; diğer kaynaklar çalışır. Belgede ID lookup keyless/limitsiz, title araması keyless saatlik 100, indirme saatlik 1.000 olarak geçiyordu; limitler değişebilir, geniş tarama/ön indirme yapılmıyor. İstenen atıf: “This product uses the TSDB API but is not endorsed by or affiliated with TSDB.”

## Keyless araştırma adayları ve kararlar

| Aday | Bulunan kanıt | Karar / açık durum |
|---|---|---|
| **PlanetDP** | `subtitlelist/listnewhepsitr` canlı liste: 293 kayıt. Fire Force S01E21, Fate/Grand Order: Babylonia S01E11, Dr. Stone S01E24, Psycho-Pass ve Ascendance of a Bookworm gibi anime kayıtları; SubRip/SSA, FPS, çevirmen ve indirme sayısı sütunları var. | Gerçek detail link/download route'u bu kontrol sırasında edinilip payload test edilmedi; bu yüzden provider yapılmadı. Anime için altyazı katalog kanıtıdır, dosya indirme kanıtı değil. Önceliklendirilmiş aday. |
| **SubF2M** | `Unconditional` Season 1 Turkish listesinde Turkish8 ve E01–E08 sürüm satırları göründü. Detail URL `/turkish/3746519` yalnız “back to subtitle list” döndürdü. | Yeni provider eklendi; indirme button'ı/endpoint'i olmayan cevapta download fonksiyonu hata verir. Payload ve format henüz doğrulanmadı. |
| **TVsubtitles.net** | Scrubs S01E05 “My Two Dads” Türkçe DVDRip/FoV SRT metadata'sı, 10.64 KB, 713 indirme; site toplam 5.392 Türkçe altyazı bildiriyor. Season sayfasında Turkish flag linkleri var. | Yeni provider eklendi. Download endpoint `download-1048.html` fetch aracıyla yalnız “Wait: 1 sec” verdi; uygulama JS token yolunu çözmeyi deniyor ama ZIP gerçek canlı payload'ı henüz doğrulanmadı. Eski katalog kayıtları bulunabilir. |
| **AnimeKalesi** | Shingeki no Kyojin S01E01 sayfasında ClauseOver çevirmen kredisi, 29 KB Türkçe altyazı ve `sa-3972-indir` URL'si; Another sayfası 12 video bölümü listeliyor. | Yeni anime-only provider eklendi; bölüm listesi/episode sayfasından indirme rotası keşfedilir. `sa-3972-indir` fetch denemesi dosya yerine sayfa/modal verdiği için download şu aşamada test edilmedi. Another 12 bölüm video katalog sayfası subtitle dosyası kanıtı değildir. |
| **SubtitleCat** | `The Last Scene 2026 TURKISH DSNP WEB-DL` sayfasında `-tr.srt` linki; SRT endpoint'i sıra numarası/timestamp ve Türkçe metin döndürdü. | Provider zaten mevcut. Metindeki “Beklemek” benzeri bariz çeviri hataları, otomatik/MT olasılığı yüksek; insan çevirisi ve kalite doğrulanmadı. SRT metin payload'ı geldi, ham byte/charset doğrulanmadı. |
| **MovieSubtitles.org** | The Substance (2024) Türkçe WEBRip/GalaxyRG kaydı: 16.45 KB, uploader PabloVader ve 140 indirme. | HTML kayıt sayfası görülmüş, `download-133036.html` fetch aracıyla HTTP 500; gerçek ZIP indirilmedi. Provider yapılmadı. |
| **TVsubtitles.net** | Yukarıda; sayfa ve episode metadata mevcut. | Yeni provider yapıldı; arşiv payload doğrulaması açık. |
| **My-Subs** | `The Rip` / `Fatma` gibi Türkçe altyazı kayıt sayfaları görüldü. | Gerçek indirme akışı test edilmedi; provider yapılmadı. |
| **AniSub** | `anisub.co` ana sayfa, arama parametreli `/api/subtitles` çağrısı dahil taşıma duyurusu döndürüyor. API dokümanı public liste/indirme ve IP başına 60/dk limitinden söz ediyor; entegrasyon rotası token istiyor. | Canlı arama JSON'u/indirilebilir dosya yok; etkin provider eklenmedi. Taşıma tamamlanıp API gerçekten açılmadan beklet. |
| **SubtitleCenter** | `/api/docs` API paused/503 duyurusu; örnek statik `download/819881?c=1` URL'si Türkçe SRT metni döndürdü. | Tekil payload, kapalı arama API'sini doğrulamaz. API yeniden açılmadan eklenmemeli. |
| **One Pace Public Subtitles** | GitHub deposu ve `.ass` ağaç düzeni; yalnız One Pace/One Piece editleri. | Bu araştırmada Türkçe (`tr`/`tur`) dosyası doğrulanmadı; genel anime altyazı sağlayıcısı değil. |
| **Türkçe Altyazı+ Stremio addon** | Repo/deployment bulundu; çoklu upstream aggregator. | Bağımsız arşiv değil, endpoint ve upstream canlılığı ayrıca test edilmedi; duplicate aggregator olarak eklenmedi. |
| **Wyzie Subs** | API key ve client-side key'i saklamama uyarısı; günlük kota. | Kullanıcıya keyless kaynak değil; EXE'ye key gömülmez, proxy kurulumunu kullanıcıya zorunlu kılan entegrasyon eklenmedi. |
| **SubDB** | Hash-only eski API; erişilemezlik raporları. | Başlık fallback yok ve erişim zayıf; yeni varsayılan değil. |

### Yeni provider'ların çalışma modeli

`subf2m.py` başlık arar, Türkçe listing'deki subtitle kartlarını ve detail sayfasında varsa downloadButton URL'sini çözer; detail/download görünmüyorsa indirme reddedilir. `tvsubtitles.py` dizi indeksi → sezon → bölüm → Turkish flag subtitle kaydını izler ve download sayfasında `sN` JS parçaları varsa arşiv yolunu kurar. `animekalesi.py` anime seri listesi → Türkçe altyazı listesi → bölüm sayfası → `sa-<id>-indir` rotasını izler; HTML/modal indirme yanıtını subtitle dosyası kabul etmez. Her üçü anahtarsızdır ve default listede yer alır; rate-limit ve site kullanım kuralları geçerlidir.

Bu üç provider için bu çalışma ortamında test edilebilen kanıtlar **liste/detay düzeyi** ile sınırlıdır; canlı dosya payload'ı success diye raporlanmamalı. Site erişim koruması / HTML değişikliği / 1 saniye download bekleme sayfası arama başarısını etkileyebilir. Hata izolasyonu diğer kaynakların devamını sağlar.

## Önceki provider araştırması ve kapsam kararları

- **TurkceAltyazi.org ve `subTR`:** unofficial scraper repo başlık+yıl/IMDb araması, ZIP çıkarma ve Windows-1254→UTF-8 dönüşümü iddia ediyor. Resmî public API teyit edilmedi; mevcut entegrasyon tutuldu, ağ/Cloudflare/DNS bağımlı.
- **MovieSubtitles.org + TVsubtitles.net:** Bazarr provider kodu/HTML kayıtları bulundu. MovieSubtitles ZIP ve TVSubtitles detail/download bu ortamda 500/Wait sayfası verdi; TVSubtitles için yeni best-effort provider eklendi.
- **AnimeKalesi:** anime video kataloğu değil, bu sayfada ayrıca ayrı Türkçe subtitle linki vardır; provider anime-only ve yalnız subtitle routes üstünden sonuç üretir. İndirici payload kalitesi/encoding henüz açık.
- **One Pace:** One Piece'e özgü `.ass`; Türkçe dosya kanıtı olmadan anime genel kaynağı sayılmaz.
- **AltyaziDB:** `altyazidb.online/subtitles/movie/tt1375666.json` keyless Stremio addon route'u Inception için Türkçe kayıt/indirme URL'leri döndürmüştü. Bu ayrı public route, resmî API key şartından farklıdır. Dosya gövdesi önceki fetch kontrolünde alınamadı.
- **Podnapisi:** erişim bulguları çelişkili, canlı endpoint doğrulanmadı.
- **OpenSubtitles REST resmi endpoint:** app key gerekir; mevcut keyless Stremio adaptöründen ayrı tutulmalı. Provider key'i dağıtılan uygulamaya gömülmemeli.
- **SubDL:** kişisel key; ortak anahtar dağıtılmamalı. **SubSource:** kişisel key ve canlı endpoint henüz doğrulanmış değil.

## Bağlantılar

- [TSDB API](https://thesubtitledb.org/developer/api) · [AltyaziDB](https://altyazidb.com/api-docs.php) · [keyless Stremio adaptörü](https://altyazidb.online/)
- [OpenSubtitles REST docs](https://opensubtitles.stoplight.io/docs/opensubtitles-api/e3750fd63a100-getting-started) · [SubDL API](https://subdl.com/developers) · [Wyzie docs](https://docs.wyzie.io/subs/intro)
- [TürkçeAltyazı.org](https://turkcealtyazi.org/) · [`subTR` repo](https://github.com/bilketay/subTR) · [Gestdown](https://api.gestdown.info/)
- [AnimeKalesi Shingeki series](https://animekalesi.com/altyazib-186-shingeki-no-kyojin.html) · [S01E01 detail/subtitle](https://animekalesi.com/indir_bolum-3972-shingeki-no-kyojin-1-bolum.html) · [Another](https://animekalesi.com/bolumler-179-another.html)
- [SubF2M Unconditional Turkish listing](https://subf2m.co/subtitles/unconditional-season-1-2026/turkish) · [detail](https://subf2m.co/subtitles/unconditional-season-1-2026/turkish/3746519)
- [TVsubtitles Scrubs S01E05 detail](https://www.tvsubtitles.net/subtitle-1048.html) · [season list](https://www.tvsubtitles.net/tvshow-26-1.html) · [download route](https://www.tvsubtitles.net/download-1048.html)
- [PlanetDP new Turkish subtitles](https://www.planetdp.org/subtitlelist/listnewhepsitr)
- [SubtitleCat sample page](https://www.subtitlecat.com/subs/1659/The%20Last%20Scene%202026%20TURKISH%20DSNP%20WEB-DL.html) · [Turkish SRT payload](https://www.subtitlecat.com/subs/1661/The%20Last%20Scene%202026%20TURKISH%20DSNP%20WEB-DL-tr.srt)
- [MovieSubtitles The Substance](https://www.moviesubtitles.org/subtitle-133036.html) · [My-Subs sample](https://my-subs.co/versions-5752-2-1-fatma-subtitles)
- [AniSub move notice](https://anisub.co/) · [API docs](https://anisub.co/api-dokumantasyon) · [SubtitleCenter paused API](https://subtitlecenter.com/api/docs)
- [One Pace subtitle repo](https://github.com/one-pace/one-pace-public-subtitles) · [Stremio Turkish addon repo](https://github.com/asildavutoglu/streamio_turkce_addon)
