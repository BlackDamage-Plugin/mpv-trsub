# Türkçe anime altyazı kaynakları — uyumluluk ve test raporu

Tarih: 7 Aralık 2026. Proje tabanı: v1.2.2; bu çalışmada sağlayıcı kodu eklenmedi veya değiştirilmedi.

## Üçüncü tur — diğer kaynaklarda arama, içerik ve adaptör kontrolü (7 Aralık)

Bu bölüm aşağıdaki önceki sonuçlardan daha günceldir. Doğrudan gerçek API/indirme aracıyla yapılan dış test ile ağ dışı mock adaptör testleri ayrı gösterilmiştir. Ağ dışı mock'larda gözlenen kayıtlardan küçük birer örnek kullanıldı; örnek URL ve gövde gerçeğin birebir indirilmesi değildir.

| Kaynak | Canlı kontrol | Karar / kısıt |
|---|---|---|
| AltyaziDB Stremio (`altyazidb.online`, projede mevcut) | Death Note S01E01 için 8, Hunter x Hunter S01E01 için 6 sonuç; Frieren S01E03 boş. Death Note için ikinci paket bağlantısı gerçek Türkçe zamanlı SRT gösterdi. | Güçlü mevcut kaynak; paket→bölüm test örneği olumlu. Yerel HTTP/Windows testi yok. |
| OpenSubtitles Stremio v3 (mevcut) | Frieren S01E03 için TR ID 11138508 ve 13015253; Hunter x Hunter S01E01 için TR kayıtlar. Frieren 13015253 indirme bağlantısı Türkçe zamanlı SRT gösterdi. | Güçlü mevcut kaynak. Aynı ID TSDB ve başka eklentide de göründüğünden üç bağımsız çeviri sayılmamalı. |
| SubDL (mevcut) | Hunter x Hunter [Türkçe sayfası](https://subdl.com/s/info/E4DJIzp2v3/hunter-x-hunter) 58 ASS bölüm listeliyor; 1. bölüm tekil bağlantısı Türkçe ASS içeriği gösterdi. Death Note E07 ayrı Türkçe SRT gösterdi ve sayfa AI translated olarak açıkça işaretliyor. | İçerik somut olarak var. Anahtar gerektiren **bizdeki API yoluyla** ve ZIP çıkarımıyla test edilmedi; sayfa aracındaki tekil indirme onunla aynı yol değildir. AI işaretini koru. |
| TürkçeAltyazı.org (mevcut) | Death Note [S01 paket](https://turkcealtyazi.org/sub/416702/desu-noto.html) ve [E36](https://turkcealtyazi.org/sub/828195/desu-noto.html) detayında Türkçe zamanlı SRT önizlemesi var. | Gerçek indirme dosyası/paket ve uygulama entegrasyonu test edilmedi. E36 kaydı OpenSubtitles kökenli olduğunu söylüyor: tekrar olabilir. |
| Anizium (mevcut) | Gerçek arama uçları `/page/search?value=Frieren`, `Death Note`, `Naruto` sayfa aracında HTTP 500; özel Cf-Control/oturum başlıkları bu araçta verilemedi. | 500 sonucundan gerçek adaptörün yetkili oturumla çalışmadığı sonucu çıkarılamaz. Çevrimdışı `_is_tr_lang` testinde `zh`, `id`, boş dil kabul edildi; yabancı altyazı riski. |
| AnimeKalesi web (mevcut) | Another için katalog → seri → bölüm → `sa-3794-indir` zinciri denendi. İndirme isteği sayfa aracında bölüm HTML'ine döndü. | Referer/cookie/binary'i aynı şekilde uygulayarak denemek gerekiyor; gerçekte çalışmaz diye kesin karar verilemez. GitHub arşivi alternatif aday. |
| SubtitleCat (mevcut) | Mushishi 1 sayfasında Turkish `Translate`; English indirme gerçek İngilizce SRT gösterdi. | Bu örnekte Türkçe mevcut dosya doğrulanmadı; İngilizceyi Türkçe saymamak gerek. |
| AniZone (yeni aday) | İki ayrı bölüm: birincisi İngilizce, Psyren 7 ise 17 dil listeliyor ama Türkçe göstermiyor. | İki örnek olumsuz, tüm katalog hakkında kesin sonuç değil. |
| AnimeTosho.net (yeni aday) | Ayrı ASS çıkarma linki XZ binary verdi, örnek diller arasında TR yok; [resmî açıklama](https://animetosho.net/about) JSON/feed ve embedded parça çıkarma anlatıyor. | Türkçe dosya ve XZ açma doğrulanmadı. .org'dan ayrı kaynak. |
| AniSub (aday) | Doküman/listeler taşınma duyurusuna yönlendi. | Canlı arama/indirme mümkün değil. |
| AniSekai, Adonis | İki forum konusu ve Adonis seri sayfası incelendi; video/harici host linkleri var. | Ayrı TR altyazı indirimi bulunmadı; giriş/gizli link veya harici host mümkün. |
| AltyaziDB resmi API (mevcut) | Belgesinde X-API-Key zorunlu; anahtarsız istekte sayfa aracı genel hata verdi. | Kişisel anahtar olmadan gerçek API testi yapılamadı. |

### Adaptörlerin çevrimdışı kontrolleri

`altyazidb.search` gerçek dönen Death Note etiketinden hazırlanmış küçük bir mock kayıtla çağrıldı: sezon 1 bölüm 1, `KR-ÇT`, 23.976 fps ve `Paket→bölüm` olarak çıktı; indiriciye yalnız mock SRT gövdesi verildi. `opensubtitles.search` gerçek Frieren kaydı + İngilizce bir mock satırla çağrıldığında Türkçe satırı döndürüp İngilizceyi eledi. Bunlar canlı uçtan uca test değildir. `subdl.search` anahtarsız `SkipProvider` verdi: kişisel anahtar girilmedikçe aramaz. `anizium._is_tr_lang` için `tr`/`tur` kabul, `en`/`jpn` ret; `zh`, `id` ve boş dil kabul gözlendi.

SubDL'nin Hunter x Hunter 1. bölüm ASS metni ile TSDB ID 14130476 metninin gösterilen başlangıçları başlık, stil, zamanlama ve çeviri kredileri açısından aynı görünüyor. Bu birden fazla kaynak olmasına rağmen aynı dosyanın yeniden sunumu olabileceğini gösterir; byte/hash karşılaştırması yapılamadı.

**Test sınırı:** Sayfa aracı ham bayt ve özel istek başlığı kontrolü sağlamaz. Harici sitelere çalışma ortamındaki Python/Windows uygulamasından bağlantı, tarayıcı cookie/referrer davranışı, ZIP açma, mpv, video senkronu ve yetkili API anahtarı test edilmedi. Test edilmiş kaynaklara bile tüm katalog için garanti verilmez. Kaynak ekleme veya kod düzeltmesi yapılmadı.

---

## 7 Aralık — genişletilmiş ikinci test turu (önceki özetin güncel düzeltmesi)

Bu bölüm aşağıdaki ilk tur bulgularını günceller. GitHub arşivlerinde ilave 32 (16 SRT, 16 ASS) ve One Pace'te 12 TR ASS seçildi; 44/44 dosya API'den gerçek byte, UTF-8, en az bir zamanlı satır ve en az üç sezgisel Türkçe kelime kontrolünü geçti. Örnekler sabit `seed=7` ile dosya yollarından seçildi; uzun seriler dosya sayıları nedeniyle daha fazla temsil edilir. Bu dar otomatik kontrol tam çeviri, doğru bölüm, bütünlük veya senkron kanıtı değildir. Önceki 6 GitHub ve 1 One Pace örneği ayrıca incelenmişti. 44 örneğin ayrıntıları bu bölümün sonunda. GitHub API için ayrıca Authorization başlığı göndermeden Another-01 dosya içeriği metadata çağrısı HTTP 200 döndü; bu yalnızca tek anonim API isteğidir, rate limitin tüm kullanıcılarda aynı olacağı anlamına gelmez.

### Gerçek ağ yanıtları: TSDB ve Stremio

- [Frieren S01E03](https://api.thesubtitledb.org/v1/by-imdb/tt22248376/season/1/episode/3?lang=tr&limit=50&ai=exclude): gerçek API iki TR SRT sonucu verdi; [13015253](https://api.thesubtitledb.org/get/13015253) indirme yönlendirmesi sayfa aracıyla Türkçe, zamanlı SRT içeriği gösterdi. Death Note S01E01 API 13 satır; [7089003](https://api.thesubtitledb.org/get/7089003) Türkçe SRT gösterdi. Bleach S01E01 6 satır ve [3862042](https://api.thesubtitledb.org/get/3862042) Türkçe SRT gösterdi; Another S01E01 5 satır ve [8674555](https://api.thesubtitledb.org/get/8674555) Türkçe SRT gösterdi. Bu dört uçtan içerik sayfa aracıyla okunabildi; bytes programın HTTP istemcisine aktarılmadı ve mpv'de açılmadı. İçeriğin tüm bölümü ve senkronu doğrulanmadı.
- Kritik veri kalitesi: Another S01E01 API [5299845](https://api.thesubtitledb.org/get/5299845) sonucunu `Lab Rats (US) - 01x01 -err0001` ismi ve `srt` formatıyla sunuyor; canlı içerik ise ASS başlığı ve yorum satırında `Another - 03` referansı taşıyor. Bu bölüm 3 olduğunun kesin kanıtı değildir (yorum eski olabilir), ancak hem seri adı hem biçim bakımından bariz şüpheli. Gerçek `thesubtitledb._items` fonksiyonuna bu API satırı ve Another S01E01 sorgusu verildi: **sonuç kabul edildi**. Benzer şekilde [5300846](https://api.thesubtitledb.org/get/5300846) API'de SRT diye etiketli ama açılan içerik ASS. İndirilen içeriğin biçimini doğrula, güven seviyesi ve şüpheli release adını göster; yanlış bölümü otomatik seçme.
- [Türkçe Altyazı+ manifest](https://streamio-turkce-addon.vercel.app/manifest.json) ve Frieren S01E03, Death Note S01E01 Stremio aramaları yanıt verdi; Frieren'de iki sonuç **OpenSubtitles**, TSDB'de gördüğümüz aynı 13015253/11138508 ID'leriyle geldi. Bunlar bağımsız çeviri sayılmamalı. Dönen Frieren VTT URL'si sayfa aracıyla gerçek Türkçe zamanlı metin verdi; kaynak bir aracı servise bağlı. mpv-trsub'a ekli değil ve otomatik çalışma/koşulları test edilmedi.
- [One Pace AL_1](https://streamio-turkce-addon.vercel.app/subtitles/other/AL_1.json) VTT, ASS ve SRT bağlantıları döndürdü. Sayfa aracı [gerçek VTT](https://streamio-turkce-addon.vercel.app/subtitles/onepace/AL_1.vtt) ve GitHub media [gerçek ASS](https://media.githubusercontent.com/media/asildavutoglu/one-pace-tr-addon/master/subs/AL_1.ass) metnini açtı. Bu, önceki yalnızca Git blob API pointer bulgusunun ötesindedir: **media yolu gerçek LFS dosyasını sunuyor**. Fakat VTT örneğinde tekrar eden ekran yazıları ve ASS'te gizlenmesi gereken uyarı metni görünür hâle gelmiş; MPV için biçim koruyan ASS tercih edilmeli, font/senkron gerçek oynatmada test edilmeli. LFS media yolu programın kendi HTTP istemcisinde ayrıca denenmedi.

### Diğer adaylarda derinleştirilmiş kontrol

- AnimeKalesi: [Another tanıtım](https://animekalesi.com/anime_tanitim-179-another.html) → [bölümler](https://animekalesi.com/bolumler-179-another.html) → [1. bölüm](https://animekalesi.com/indir_bolum-3794-another-1-bolum.html) zincirinde TR dosya linki ve 28 KB bilgisi görüldü. `altyazib-179-another.html` bölüm listesine yönlendi. Önceki raporda eski indeks linkleri hakkındaki çıkarım yalnızca sayfa aracının dönüştürdüğü görünür bağlantılara dayanır: gerçek ham HTML'de aranan bağlantılar olabilir; sağlayıcı arızası kesin değil. İndiriciye ilişkin uygulama HTTP/binary testi hâlâ yapılmadı.
- [AniSekai kategori](https://anisekai.com/forum/kategori/1472-fansub-yapilmamis-animeler-srt-altyazili/) ve iki konu incelendi: Maou-sama örneği Streamtape video adresleri gösteriyor, Hikaru no Go Turbobit bağlantıları gösteriyor; ayrı indirilebilir SRT/ASS doğrulanmadı. Forum üyelik ve gizli bağlantı uyarısı da gösteriyor. Otomatik altyazı kaynağı olarak uygunluğu kanıtlanmadı.
- [Adonis Shingeki](https://adonisfansub.com/shingeki-no-kyojin/) sayfasında Google Drive video klasörü bağlantısı var; ayrıca altyazı olduğu gösterilmedi. Klasörün içeriği kontrol edilmedi.
- [AniZone örnek bölüm](https://anizone.to/anime/8gjsqbwh/10) Japonca ses + İngilizce softsub gösterdi; bu örnekte Türkçe yok. Sitenin bütün içeriğinde Türkçe yok denemez.
- [AnimeTosho.net örnek](https://animetosho.net/view/710490): 15 ayrı dilde ASS listesi ve her biri için ayrı indirme var, fakat örnekte Türkçe yok. Bir İngilizce indirme isteği XZ sıkıştırılmış binary verdi; sayfa aracı binary'yi metin gösterdiğinden açma ve içeriği doğrulanmadı. XZ desteği de ayrıca gerekir. .net, eski .org'dan ayrı hizmettir.
- SubtitleCat Mushishi 1 sayfasında Türkçe için indirme değil `Translate` yazıyor; bu örnekte hazır Türkçe yok. SubDL Hunter x Hunter sayfası katalog içeriyor; bir Türkçe indirme gerçeklenmedi. AltyaziDB'nin resmi API belgesi tüm istekler için kişisel anahtar gerektiğini doğruluyor. TürkçeAltyazı.org Death Note sayfası açıldı; dosya indirilmedi. Anizium ana sayfa, x alan adı ve API kökü sayfa aracında 500 verdi, gerçek sağlayıcı arama ucu/özel başlıkları test edilmedi. AniSub hâlâ taşınma duyurusu.

### İlave 44 örneğin sonuçları

| Kaynak | Yol | Bayt | Zamanlı satır | TR kelime eşleşmesi |
|---|---|---:|---:|---:|
| anime | `altyazilar/Hunter x Hunter (2011)/Hunter x Hunter (2011)-78.srt` | 25914 | 334 | 132 |
| anime | `altyazilar/Dragon Ball Z/Dragon Ball Z-118.srt` | 16611 | 224 | 128 |
| anime | `altyazilar/Naruto Shippuuden/Naruto Shippuuden-196.srt` | 21933 | 314 | 164 |
| anime | `altyazilar/Zetsuen no Tempest/Zetsuen no Tempest-02.srt` | 29195 | 395 | 221 |
| anime | `altyazilar/Bleach/Bleach-133.srt` | 29950 | 409 | 229 |
| anime | `altyazilar/Bleach/Bleach-314.srt` | 22575 | 345 | 148 |
| anime | `altyazilar/One Piece/One Piece-562.srt` | 19238 | 252 | 88 |
| anime | `altyazilar/Clannad/Clannad-12.srt` | 22303 | 313 | 183 |
| anime | `altyazilar/Made in Abyss/Made in Abyss-04.srt` | 20242 | 276 | 103 |
| anime | `altyazilar/Pupa/Pupa-01.srt` | 1402 | 23 | 8 |
| anime | `altyazilar/Bleach/Bleach-207.srt` | 23224 | 297 | 198 |
| anime | `altyazilar/One Piece/One Piece-350.srt` | 22389 | 302 | 128 |
| anime | `altyazilar/Fairy Tail (2014)/Fairy Tail (2014)-76.srt` | 22082 | 296 | 138 |
| anime | `altyazilar/Beelzebub/Beelzebub-38.srt` | 29949 | 419 | 193 |
| anime | `altyazilar/Bleach/Bleach-93.srt` | 19572 | 265 | 140 |
| anime | `altyazilar/Naruto Shippuuden/Naruto Shippuuden-69.srt` | 39597 | 561 | 290 |
| anime | `altyazilar/Overlord/Overlord-11.ass` | 112324 | 673 | 311 |
| anime | `altyazilar/Boku wa Tomodachi ga Sukunai/Boku wa Tomodachi ga Sukunai-02.ass` | 49317 | 507 | 218 |
| anime | `altyazilar/Ixion Saga DT/Ixion Saga DT-20.ass` | 47411 | 523 | 233 |
| anime | `altyazilar/Claymore/Claymore-02.ass` | 25779 | 279 | 139 |
| anime | `altyazilar/The Twelve Kingdoms/The Twelve Kingdoms-18.ass` | 43383 | 389 | 145 |
| anime | `altyazilar/Owari no Seraph/Owari no Seraph-24.ass` | 28755 | 305 | 100 |
| anime | `altyazilar/Black Rock Shooter/Black Rock Shooter-06.ass` | 38276 | 277 | 90 |
| anime | `altyazilar/Trigun/Trigun-06.ass` | 30546 | 336 | 135 |
| anime | `altyazilar/Dragon Ball Super/Dragon Ball Super-09.ass` | 26909 | 279 | 93 |
| anime | `altyazilar/Hataraku Maou-sama!/Hataraku Maou-sama!-05.ass` | 66752 | 549 | 218 |
| anime | `altyazilar/Blood Lad/Blood Lad-06.ass` | 43721 | 449 | 261 |
| anime | `altyazilar/Youkoso Jitsuryoku Shijou Shugi no Kyoushitsu e/Youkoso Jitsuryoku Shijou Shugi no Kyoushitsu e-10.ass` | 41005 | 371 | 159 |
| anime | `altyazilar/One Piece/One Piece-867.ass` | 26701 | 230 | 76 |
| anime | `altyazilar/Ballroom e Youkoso/Ballroom e Youkoso-13.ass` | 28991 | 332 | 154 |
| anime | `altyazilar/Hanasaku Iroha/Hanasaku Iroha-22.ass` | 25296 | 272 | 131 |
| anime | `altyazilar/Bakuman/Bakuman-21.ass` | 51230 | 472 | 241 |
| pace | `ass-files/33 - Whole Cake Island/Bölüm 10 - Doğu Mavi'ye (Manga 841-842) (Ep. 804-806)/TR-subtitle.ass` | 30619 | 343 | 120 |
| pace | `ass-files/18 - Water Seven/Bölüm 3 - Korsan Kaçırma Olayı (Manga 326-329) (Ep. 232-234)/TR-subtitle.ass` | 61479 | 654 | 301 |
| pace | `ass-files/24 - Impel Down/Bölüm 6 - Umut Işığı (Manga 537-538) (Ep. 438-440)/TR-subtitle.ass` | 39504 | 442 | 167 |
| pace | `ass-files/30 - Punk Hazard/Bölüm 18 - Yeni Çağın Devralınması! (Manga 689-690) (Ep. 615-616)/TR-subtitle.ass` | 30075 | 274 | 134 |
| pace | `ass-files/18 - Water Seven/Bölüm 8 - Şeytan (Manga 340-342) (Ep. 240-241)/TR-subtitle.ass` | 41716 | 433 | 189 |
| pace | `ass-files/32 - Zou/Bölüm 2 - Mink Kabilesi (Manga 804-805) (Ep. 753-754)/TR-subtitle.ass` | 30230 | 335 | 134 |
| pace | `ass-files/18 - Water Seven/Bölüm 14 - Tam İsabet (Manga 358-359) (Ep. 250-251, 256, 320)/TR-subtitle.ass` | 42250 | 417 | 159 |
| pace | `ass-files/33 - Whole Cake Island/Bölüm 17 - Yalancı (Manga 855-856) (Ep. 823-825)/TR-subtitle.ass` | 30230 | 336 | 100 |
| pace | `ass-files/26 - Marineford/Bölüm 13 - Değişim Sürecindeki Çağ (Manga 572-573) (Ep. 481-482)/TR-subtitle.ass` | 30091 | 304 | 116 |
| pace | `ass-files/33 - Whole Cake Island/Bölüm 11 - Luffy, Sanji'ye Karşı (Manga 843-844) (Ep. 806-808)/TR-subtitle.ass` | 26485 | 300 | 94 |
| pace | `ass-files/19 - Enies Lobby/Bölüm 3 - Enies Lobby Ana Ada Treni (Manga 379-380) (Ep. 266-267)/TR-subtitle.ass` | 802585 | 4676 | 102 |
| pace | `ass-files/17 - Long Ring Long Land/Bölüm 4 - Dövüş (Manga 313-316) (Ep. 212, 215, 217-218)/TR-subtitle.ass` | 50928 | 565 | 234 |

---

## Kapsam ve sınırlar

Çalışma ortamının doğrudan ağ erişimi GitHub ve belirli paket alan adlarıyla sınırlıdır. GitHub dosyaları `gh api` ile alındı; diğer siteler sayfa görüntüleme aracıyla kontrol edildi. Bu iki erişim yolu aynı ağ, oturum veya HTTP davranışına sahip değildir. Dolayısıyla web sayfasının açılması mpv-trsub'un `Http` istemcisinin de erişebileceğini göstermez. GitHub sorguları mevcut `gh` oturumuyla yapıldı; uygulamada kimlik doğrulamasız kota ve erişim ayrıca test edilmedi. mpv, ffmpeg, gerçek anime videoları ve Windows ortamı mevcut değildi: görsel gösterim, font, zamanlama ve tam indirme→mpv testi yapılmadı.

Dilin belirlenmesinde örnek metinlerde Türkçe/İngilizce kelime sayımları kullanıldı; bu otomatik sezgisel kontroldür, tercümenin bütünlüğünü veya doğruluğunu ispatlamaz. Dosya başına cue sayısı SRT zamanlama okları veya ASS Dialogue satırları sayılarak ölçüldü; tam sözdizimi doğrulayıcısı değildir.

## Özet kararlar

| Kaynak | Gerçek Türkçe dosya | Erişim ve uyumluluk bulgusu | Karar |
|---|---|---|---|
| [AnimeKalesi GitHub](https://github.com/ewgsta/animekalesi) | 6 örnekte Türkçe metin ve zamanlı satırlar var | GitHub API'den gerçek byte'lar alındı; mevcut core ile kaydetme testi geçti; sağlayıcı henüz yok | En güçlü yeni aday; eşleştirme ve uçtan uca testler sonrası |
| [AnimeKalesi sitesi](https://animekalesi.com/) | Site örnek bölümde ayrı Türkçe dosya bağlantısı gösteriyor; payload alınamadı | Mevcut adaptörün beklediği seri link biçimi sitede görülenle uyuşmuyor | Mevcut sağlayıcı güncel sayfanın ham HTML'iyle ve gerçek indirmeyle test edilmeli |
| [One Pace](https://github.com/asildavutoglu/one-pace-tr-addon) | `ass-files` altında bir TR ASS ve karşılaştırma için EN ASS alındı | Türkçe/İngilizce aynı ağaçta; `subs` LFS pointer; One Pace özel bölümleme | Sadece One Pace için koşullu aday |
| [AniSub](https://anisub.co/) | Bu turda dosya alınmadı | Katalog şu an taşınma duyurusuna dönüyor | Yeniden açılana kadar bekle |
| [The Subtitle DB](https://thesubtitledb.org/) | Bu turda canlı dosya testi yok | Ana sayfa açıldı; mevcut sağlayıcı var | Mevcut sağlayıcıyı gerçek ağda test et |
| Anizium | Bu turda canlı dosya testi yok | `anizium.co` sayfa getirmesi HTTP 500 verdi; sağlayıcının API uçlarının testi değildir | API ve kullanıcının yetkili oturumuyla ayrıca test et |
| [AnimeTosho.org](https://animetosho.org/) | Türkçe dosya alınmadı | Resmî duyuru: güncellemeler durdu, depolama/ek dosya ve API kapanacak | Yeni entegrasyon için uygun değil |
| [AnimeTosho.net](https://animetosho.xyz/) | Türkçe dosya alınmadı | .xyz .net'e yönlendi, ana sayfa erişilebilir; ayrı hizmet | Ancak TR örnek indirme doğrulanırsa değerlendir |
| [AniZone](https://anizone.to/) | Türkçe dosya alınmadı | Ana sayfa açıldı; Türkçe ayrı parça/indirme kanıtı yok | Aday, henüz uyumluluk kanıtı yok |
| Fansub ve izleme siteleri, NollySub, diğer arşivler | Bu turda gerçek Türkçe örnek alınmadı | Katalog, video ya da aracı proje olması ayrı Türkçe altyazı kanıtı değil | Örnek dosya ve erişim bulunmadan ekleme önerilmez |

## AnimeKalesi GitHub — ayrıntılı deney

Ağaç `main` commit `2bf6fe5775ce427bf937c0fd4dedfe7edb1c2fe1` üzerinden alındı. GitHub `recursive` sonucu `truncated=false`: `altyazilar/` altında 232 doğrudan seri klasörü, 5.355 SRT ve 2.378 ASS, toplam 7.733 altyazı uzantılı dosya; ayrıca 139 ZIP ve 2 TTF. Bunlar farklı bölüm veya farklı çeviri sayısı değildir. Örneğin Bleach 365, Mushishi 26 ve Another 12 SRT yolu, Death Note 37 SRT yolu bulunuyor. ZIP içeriği ve bütün arşiv dosyaları test edilmedi.

Aşağıdaki dosyalar GitHub blob API'si üzerinden indirilip decode edildi ve gerçek `core.write_subtitle` ile geçici klasöre yazıldı. Tüm örneklerde UTF-8 decode, belirtilen sayıda zamanlı satır ve testte kullanılan Türkçe kelimeler bulundu. Yeniden okununca satır sonları normalize edilmiş içerik korundu; `.ass`/`.srt` uzantısı korundu.

| Örnek | Bayt | Zamanlı satır | Sonuç |
|---|---:|---:|---|
| Another/Another-01.srt | 27.725 | 372 | SRT, TR kelime kanıtı; kayıt geçti |
| Bleach/Bleach-01.srt | 25.269 | 327 | SRT, TR kelime kanıtı; kayıt geçti |
| Boku no Hero Academia 2/Boku no Hero Academia 2-01.srt | 26.891 | 318 | SRT, TR kelime kanıtı; kayıt geçti |
| Death Note/Death Note-01.srt | 27.851 | 370 | SRT, TR kelime kanıtı; kayıt geçti |
| Mushishi/Mushishi-03.srt | 19.633 | 267 | SRT, TR kelime kanıtı; kayıt geçti |
| Shingeki no Kyojin 2/ANKASNK2.01(26).ass | 32.800 | 258 | ASS, TR kelime kanıtı; kayıt geçti |

GitHub depoda herkesçe görülebilen dosyalar var, ancak bu testte kimlik doğrulanmış API kullanıldı. `raw.githubusercontent.com` uygulama üzerinden, GitHub LFS ve anonim API kotası test edilmedi. Dosyalarda video sürümüne uygun senkron veya ilgili fontun kurululuğu doğrulanmadı. Depoda lisans dosyası görülmedi; bu içeriğin dağıtımına izin olduğu anlamına gelmez. Arşiv AnimeKalesi kaynaklı olduğundan web sitesiyle örtüşmesi beklenir; dosyalar arası birebir hash karşılaştırması yapılmadı.

### Gerçek eşleştirme riskleri

Gerçek `core.parse_media` testinde `Another - 01.mkv` → başlık Another, bölüm 1, anime=True; `Mushishi - 03 [1080p].mkv` → bölüm 3, anime=True. Ancak `Shingeki no Kyojin S02E01.mkv` ve `Boku no Hero Academia S02E01.mkv` sezon 2 bölüm 1 olarak ayrıştırılırken `is_anime=False`. Mevcut sağlayıcı `q.is_anime` koşulunu kullanıyor; aynı koşulla kurulacak yeni sağlayıcı bu örneklerde atlanabilir. `title_matches` hem ana seri adına hem sonuna `2` eklenmiş ada olumlu sonuç verdi: arama, sezonu ayrıca ele almazsa yanlış sezon seçebilir. `ANKASNK2.01(26).ass` gibi adlarda 01 sezon içi, 26 mutlak bölüm olabilir; otomatik varsayım yapılmamalı. Takma ad/seri kimliği, özel bölüm ve sezon eşleme testleri gereklidir.

## One Pace — ayrıntılı deney

Ağaç `master` commit `7c6d902ee6f92971b809d1bc17eab6d1c36341c6` üzerinden ve `truncated=false` olarak alındı. 1.104 ASS, 154 SRT yolu mevcut. Dosyalar birbirinden bağımsız bölüm veya Türkçe dosya sayısı değildir.

- `ass-files/10 - Whisky Peak/.../TR-subtitle.ass`: GitHub blob API'den 39.857 bayt, 447 Dialogue satırı, Türkçe kelime kanıtı. `core.write_subtitle` ASS olarak kaydetti, satır sonu normalizasyonu dışında içeriği korudu.
- Aynı klasörde `EN-subtitle.ass`: 39.848 bayt, 451 Dialogue; İngilizce kelime ağırlığı. Dil seçilmeden sonuç gösterme yanlış dil riski taşır.
- `subs/AL_1.srt` ve `subs/AL_1.ass`: GitHub blob API yalnızca 130 baytlık **Git LFS pointer** döndürüyor; gerçek altyazı değil. `.gitattributes` bu klasörün ASS/SRT dosyalarını LFS olarak işaretliyor. Ağaçta `subs/` altındaki 596 altyazı yolunun tamamı pointer boyutunda; iki örneğin pointer olduğu doğrudan doğrulandı. Git blob API ile hepsi çekilip altyazı gibi yazılmamalı. LFS gerçek nesnesinin erişimi ayrıca test edilmeli. Gerçek `write_subtitle` pointer'ı reddetmedi; kaydetme başarısı geçerli altyazı anlamına gelmez.
- `One Pace - Whisky Peak 01.mkv` örneğinde `parse_media` bölüm çıkarmadı, `is_anime=False`. Arc/bölüm eşlemesi için özel mantık gerekiyor. Dosya ağacındaki manga/normal bölüm numaraları normal One Piece sürümünün zamanlamasıyla aynı değildir.
- Depo README'si projenin birleşik eklentiye taşındığını ve altyazıların One Pace kamu altyazı deposundan geldiğini söylüyor; mükerrer kaynak sayılmamalı. Güncel kapsam ve LFS ile gerçek indirme doğrulanmadı.

## AnimeKalesi sitesi — güncel sayfa ve mevcut adaptör

[Tüm seriler](https://animekalesi.com/tum-anime-serileri.html) sayfa getirme aracında 240 seri gösteriyor ve gösterilen örnek bağlantılar `anime_tanitim-...`. Mevcut `providers/animekalesi.py` seri indeksinde `bolumler-...` içeren bağlantı bekliyor ve bunlardan `altyazib-...` üretmeye çalışıyor. Bu açık bir uyumsuzluk sinyalidir; sayfa aracı ham HTML vermediğinden sayfada gizli/eski bağlantılar bulunup bulunmadığını bu test tek başına kesinleştirmez.

[Hunter x Hunter 2011 1. bölüm](https://animekalesi.com/indir_bolum-6185-hunter-x-hunter-2011-1-bolum.html) sayfası 23 KB Türkçe altyazı ve `sa-6185-indir` bağlantısı sunuyor. Sayfa getirme aracı bu indirme bağlantısına gittiğinde bölüm HTML sayfasına döndü; binary indirme, yönlendirme ve referer/cookie ile doğrudan uygulama davranışı bu araçla test edilmedi. **Dosyanın bozuk olduğunu da indirmenin başarılı olduğunu da söyleyemeyiz.**

## Sonraki uygulama ve kabul testleri

1. Gerçek ağ erişimi olan Windows ortamında mevcut AnimeKalesi adaptörünü en az 3 seri/2 sezon için gerçek HTML ve binary indirmeyle test et; indeks değişimini onayla. Site kullanım koşullarını ve erişim sınırlamalarını dikkate al.
2. GitHub arşivi için önce bir sağlayıcı tasarla: katalog önbelleği, zamanaşımı, kota/hata yönetimi, güvenli URL, yalnız destekli uzantı ve içerik doğrulaması; is_anime=False durumları da dikkate alınmalı.
3. Çok sezonlu seri, mutlak numara, OVA, farklı seri yazımı, aynı adlı farklı seri ve One Pace için yanlış eşleşmeyi reddeden otomatik testler ekle. LFS pointer, HTML, boş dosya ve hatalı içerik reddedilmeli.
4. Gerçek medya üzerinde SRT/ASS açma, Türkçe karakter, ASS font/stil ve farklı sürümlerin senkronu denenmeli. Sonuçları tarih, kaynak ve ağ ortamıyla kaydet.
5. AniSub taşınma sonrası resmi API politikası ve gerçek arama/indirme ile; diğer sağlayıcılar da yetkili kullanıcıların gerçek ağ ve hesaplarıyla test edilmeli. Anahtar, oturum veya kişisel veri bu rapora kaydedilmemeli.

## Regresyon

`python3 -m unittest discover -s tests -q`: 64 test geçti; mevcut ResourceWarning'ler var. Bunlar mock/birim testleri olup yeni kaynakların canlı sistemde çalıştığını veya Windows/mpv davranışını kanıtlamaz.
