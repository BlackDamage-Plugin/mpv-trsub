# trsub — Yeni Kaynak Adayları (araştırma raporu)

> Tarih: 2026-12-07 · Durum: **araştırma**, hiçbiri henüz kodlanmadı.
> Bu belge "eklentiye hangi siteler/servisler daha eklenebilir, nasıl eklenir, ne kadar emek ister" sorusunu yanıtlar.

## 0. Önce dürüst uyarı: doğrulama sınırı

Bu oturumun sandbox'ında **dış ağ neredeyse tamamen kapalı** (github.com / raw.githubusercontent.com / api.github.com çalışıyor, diğer tüm alan adları TLS `SSL_ERROR_SYSCALL` veriyor).
Yani aşağıdaki tablolarda "site ayakta mı" bilgisini **ben canlı test edemedim**. Durumlar şu üç kaynaktan geliyor:

1. Çalışan açık kaynak kod (Bazarr / Bazarr+ Provider Hub / a4kSubtitles / Kodi eklentileri / Stremio eklentileri) — "bu site bugün hâlâ kazınıyor" demenin en güçlü kanıtı,
2. Ekim–Aralık 2026 tarihli güncel web kaynakları,
3. Site sahiplerinin kendi duyuruları (AltyazıDB gibi).

Kod yazarken yapılacak ilk iş, ağ erişimi olan bir makinede `python scripts/trsub/backend/trsub.py selftest` + hedef siteye tek `curl` atmak. **Hiçbir satırı "canlı doğrulandı" diye işaretlemedim.**

---

## 1. Mevcut durum (kayıt defteri ile README çelişiyordu)

`providers/__init__.py` içindeki `ALL` listesi 10 kaynak içeriyor:

```
cache, altyazidb, opensubtitles, turkcealtyazi, yifysubtitles,
gestdown, anizium, subdl, subsource, subtitlecat
```

`README.md` tablosunda ise **`yifysubtitles`, `gestdown`, `anizium` yoktu** — yani çalışan üç kaynak kullanıcıya hiç duyurulmuyordu. Bu raporda README tablosunu güncelledim (bkz. aynı commit).

Ayrıca güncel dış bilgi: **turkcealtyazi.org Haziran 2026'dan beri aralıklı olarak erişilemiyor** (DonanımHaber'de "turkcealtyazi.org (elveda)" başlığı, Haziran 2026). Adapter kalabilir ama `SkipProvider` + anlaşılır hata satırı üretmesi kritik; kullanıcı menüde "site kapalı" görüp diğer kaynaklara geçebilmeli.

---

## 2. Aday kaynaklar — kademelere göre

Sütunlar: **TR** = Türkçe altyazı veriyor mu · **Anahtar** = API anahtarı/hesap gerekiyor mu · **Uygunluk** = mevcut `search()/download()` sözleşmemize ne kadar hazır (1 zor … 5 neredeyse kopyala-yapıştır) · **Emek** = tahmini iş.

### Kademe A — Türkçe odaklı, doğrudan eklenebilir (öncelik)

| # | Kaynak | Tür | TR | Anahtar | Uygunluk | Emek | Not |
|---|---|---|---|---|---|---|---|
| A1 | **AnimeKalesi** — `animekalesi.com/tum-altyazilar.html` | Anime altyazı arşivi (8.600+ bölüm, 240 seri) | ✅ hepsi | yok | 5 | 2–3 sa | Site *altyazı indirme sitesi* olduğunu açıkça söylüyor; "senkronlu, ses-görüntü uyumlu" diyor. 2008'den beri. **En net kazanç.** |
| A2 | **AltyazıDB yeni API** — `altyazidb.com` | Film / dizi / anime | ✅ | kullanıcı anahtarı (ücretsiz) | 4 | 2 sa | Zaten `altyazidb.online` (Stremio, anahtarsız) kullanıyoruz. Sitenin kendi API'si + kendi "**MPV Subfinder**" aracı var → bizim için hazır referans istemci. |
| A3 | **TR Altyazı aggregator** — `tr-altyazi.altyazi.workers.dev` | Türkçe Altyazı + YIFY + OpenSubtitles birleşik + ortak önbellek DB | ✅ | yok | 5 | 1–2 sa | Stremio eklentisi; anahtarsız, ZIP açar, bozuk ş/ğ/ı onarır. Bizim üç kaynağımızı zaten kapsıyor → **ek kaynak değil, yedek/kapalı-site sigortası** olarak değerli. |
| A4 | **SubSource / SubDL / OpenSubtitles** | — | ✅ | var | — | — | **Zaten var**; sadece gerçek anahtarla canlı doğrulanmayı bekliyor (T-05, §B). |

> A1 + A2 birlikte anime ve yeni çıkan film/dizi tarafını ciddi biçimde kapatıyor: anime için AnimeKalesi, genel için AltyazıDB API.

### Kademe B — Çok dilli büyük arşivler, TR içeren (kolay eklenir, TR isabeti değişken)

| # | Kaynak | TR | Anahtar | Uygunluk | Not / risk |
|---|---|---|---|---|---|
| B1 | **subf2m.co** | ✅ (32 dil listesinde) | yok | 4 | Subscene'in tasarımını sürdüren en büyük arşiv; indirme ZIP. Cloudflare ara ara zorlar. |
| B2 | **sub-scene.com** (Subscene klonu) | ✅ | yok | 4 | `subscene.best/cam` gibi "sahte Subscene"lardan farklı: kendi arşivi + Subscene mirası. Kaynak kod referansı hazır (Bazarr+ `sub_scene` provider'ı, `subscene.best` şeması: `div.search-result`, `td.a1/a40`). |
| B3 | **BSPlayer subtitles SOAP** — `s*.api.bsplayer-subtitles.com/v1.php` | ✅ | yok (anonim logIn) | 4 | **Hash + boyut ile** arama → senkron isabeti çok yüksek. Yanıt gzip'li SRT. Uzun süredir stabil; iki bağımsız açık kaynak istemci var (a4kSubtitles, realgam3). |
| B4 | **Subvault** — `api.subvault.tv` (eski `api.gestdown.info`) | ✅ | yok | 5 | **Bizdeki `gestdown` sağlayıcısının yeni adresi.** Bazarr Ekim 2026'da taşıdı, canlı test 12/12 geçmiş. Bizim dosyada sadece `BASE` değişecek → en ucuz iş. |
| B5 | **Wyzie Subs** — `sub.wyzie.io` | ✅ (90+ dil) | ücretsiz anahtar (günde 1.000 istek) | 5 | **Aggregator**: tek uç nokta, 15 kaynağı tarıyor; IMDB/TMDB id + sezon/bölüm ile arama, `to=srt` ile dönüştürme. Ücretsiz anahtarda 4 kaynak (charlie, oscar, quebec, xray) — "quebec" çok dilli + makine çevirisi. Tek adapter ile 4–15 kaynak. |
| B6 | **TVsubtitles.net** | ✅ | yok | 4 | Dizi odaklı, açık "eski diziler" için en iyi. ZIP. |
| B7 | **iSubtitles / My-Subs / Moviesubtitles** | ✅ | yok | 3 | Hepsi "başlık sayfası → ZIP" şeması, aynı kalıpla yazılır. TR isabeti Subf2m'den düşük. |
| B8 | **SubDB** — `api.thesubdb.com` | ✅ (`tr` dil listesinde) | yok | 3 | Hash tabanlı, **arama yok** (sadece bildiğin dosya için). Bizim `core.os_hash` zaten OpenSubtitles 64-bit hash üretiyor; SubDB farklı (ilk+son 64 KB, boyut yok) → 10 satır ek hash fonksiyonu. Arşiv küçük. |
| B9 | **Addic7ed** | kısmi | kullanıcı/çerez | 2 | Türkçe nadir; captcha + giriş. **Önermem** (B4 zaten Addic7ed aynası). |

### Kademe C — Anime (Kademe A1'i tamamlar)

| # | Kaynak | TR | Anahtar | Uygunluk | Not |
|---|---|---|---|---|---|
| C1 | **AnimeKalesi** | ✅ | yok | 5 | A1 ile aynı; anime tarafının birincil kaynağı. `.ass/.srt` doğrudan indirme. |
| C2 | **AnimeciX** — `animecix.tv/secure` + `tau-video.xyz` | ✅ (çoğu bölümde ASS) | yok | 3 | İmzalı (signer) API + ayrı video servisi; Stremio/Kodi/Rust istemcileri var. ASS→SRT dönüşümü bizde `write_subtitle` tarafında zaten var. Emek yüksek ama TR anime kapsaması çok geniş. |
| C3 | **Anizium** | ✅ | `user-session` | — | **Zaten var** (`providers/anizium.py`). |
| C4 | **OpenAnime** (`openani.me`) | ✅ | token (Vanguard) | 2 | Eski **AniSub** arşivi buraya taşındı. Stream uçları jetonsuz 404 dönüyor → anahtar/kullanıcı oturumu şart, kırılgan. |
| C5 | **AnimeTosho / Kitsunekko** | ✅ (kısmi) | yok | 3 | Torrent eklerinden gömülü altyazı çıkarma mantığı; "bölüm → dosya" eşleştirmesi bizim `episode_in_name` ile uyumlu ama altyapı (torrent meta) ağır. |

### Kademe D — Yayın sitelerinin gömülü Türkçe VTT'leri (yüksek risk, yüksek isabet)

DiziYou, HDFilmCehennemi, Dizibox, Dizipal, FullHDFilmizlesene gibi siteler **kendi Türkçe altyazısını** HLS ile birlikte servis ediyor (çoğu zaman `.vtt`, bazen `.ass`). Bunlar gerçek "altyazı arşivi" değil; **oynatıcı altyazısı**.

- **Artı:** İzlenen bölüm için neredeyse her zaman Türkçe altyazı var, senkron birebir.
- **Eksi:** Referer/Origin zorunlu, AES-128 HLS, sürekli domain değişimi (`.live`, `.one`, `.to`, `.surf`…), Cloudflare. Her site için ayrı resolver = yüksek bakım maliyeti. Ayrıca hukuki/etik olarak "altyazı arşivi" sitelerinden farklı bir yerde duruyor.
- **Öneri:** Bu işi **çekirdek sağlayıcı yapmayalım.** İstersen ayrı, varsayılan **kapalı** bir "stream-altyazı" modülü (`trsub.conf: stream_subtitles=no`) olarak, yalnızca diğer tüm kaynaklar 0 sonuç verdiğinde devreye girsin. Referans kodlar hazır: `n0nverba/stremio-tr-sources`, `inadinatv/hdfilmcehwnemi-bot`, `Batuhan4/fullhdfilmizlesene-stremio`, `castiel430/CastSinema-Addons`, `ttuloglu/nuvio-tr-plugins`.

### Kademe E — Site değil, "altyazı üretme / çıkarma" (boşluğu kapatır)

| # | Yöntem | Ne yapar | Emek | Not |
|---|---|---|---|---|
| E1 | **Gömülü altyazı çıkarma** | Videodaki `tr` altyazı akışını `ffmpeg` ile `.srt`'ye yazar | 1–2 sa | Site tamamen kapalıysa son çare. mpv/ffmpeg zaten kullanıcıda var. Bazarr+ "Embeddedsubtitles" aynısını yapıyor. |
| E2 | **Whisper (yerel ASR)** | Altyazı hiç yoksa konuşmadan Türkçe/İngilizce altyazı üretir | 4–6 sa + donanım | `whisper.cpp` ya da kullanıcının kendi Whisper servisi. İnternetsiz çalışır. |
| E3 | **Senkron düzeltme** | İndirilen altyazıyı videoya hizalar (fps 23.976↔25, sabit kayma) | 3–4 sa | `arslanberke/stremio-tr-altyazi` referans. Şu an menüde sadece `sub-fps` kısayolu var. |

### Kademe F — Kod/kaynak olarak kullanacağımız repolar (kopyalamadan, şema referansı)

| Repo | Ne için | Lisans dikkat |
|---|---|---|
| **LavX/bazarr-provider-catalog** — `providers/` (74 sağlayıcı, hepsi stdlib) | Her site için hazır ayrıştırma şeması: `turkcealtyaziorg`, `animekalesi`, `sub_scene`, `subf2m`, `tvsubtitles`, `bsplayer`, `isubtitles`, `my_subs`, `moviesubtitles`, `subsource`, `yifysubtitles`, `subvault` eşdeğeri | **MIT** → şema okumak serbest |
| **morpheus65535/bazarr** | Güncel site listesi + `subliminal_patch` provider'ları (SubSource/Subvault/Subscene davranışı) | **GPL-3.0** → kod kopyalamak bulaştırır; sadece davranış okunur |
| **a4k-openproject/a4kSubtitles** | `services/bsplayer.py` — SOAP gövdesi, `AppID`, gzip indirme | GPL → aynı uyarı |
| **bilketay/subTR**, **aflextr/turkcealtyaziorg-stremio-addon**, **gorlev/turkcealtyaziorg-stremio-addon** | turkcealtyazi akışı (`find.php` → `/mov/` → `/sub/` → `POST /ind`), ZIP'ten bölüm seçme, ISO-8859-9 → UTF-8 | MIT |
| **fat1h-ozturk/sub-indir** | Türkçe odaklı CLI: TA + OS + Podnapisi + BSPlayer bir arada, FPS/senkron motoru fikri | kontrol et |
| **Ultimate Smart Subs (uss.ezerche.com)** | Altyazı kaynak matrisi: TA / ADB / OSv3 / OS / SubDL / SubSource / TVsubtitles / Jimaku + "AI çeviri yedekleme" akışı | kapalı kaynak, davranış referansı |
| **AltyazıDB duyuru sayfası** | Sitenin kendi "MPV Subfinder" ve "Stremio/Nuvio" entegrasyonları — API sözleşmesini en hızlı buradan görürüz | — |

---

## 3. "Bunlar ölü / eklemeyelim" listesi

| Kaynak | Durum |
|---|---|
| **subscene.com** | 2 Mayıs 2024'te kapandı. Bugün "Subscene geri döndü" diyen alan adları (sub-scene.com hariç klonlar, subscene.best, subscene.cam, subscene.vip) aynı arşivin kopyası; **eski Subscene şifresi isteyenlere şifre verilmemeli.** |
| **planetdp.org** | 2026 itibarıyla salt-okunur statik arşiv → zaten çıkarıldı. |
| **anisub.co** | OpenAnime'ye taşındı → çıkarıldı (C4). |
| **subs4free / subs4series** | Bazarr bu ikisini Kasım 2026'da "site tamamen çalışmıyor, çok katmanlı anti-bot" diyerek kaldırdı. |
| **podnapisi.net** | Bu ağda/BTK'de DNS engeli; zaten çıkarıldı. DoH/proxy ile dönerse `cache` benzeri sessiz atlama ile geri gelebilir. |
| **Onsraman (WordPress)** | Automattic Hashcash + OneDrive `migratedtospo` 401 → çıkarıldı. Yazarın linkleri elle paylaşılabilir, adapter anlamsız. |
| **Subf2m'in aynası sanılan siteler / "altyaziindir" tarzı reklam çiftlikleri** | `.exe`/kurulum isteyenler, pop-up çiftlikleri → ekleme. |

---

## 4. Önerilen uygulama sırası

### Sprint 1 — "en ucuz 4 kazanç" (1 gün)
1. **B4 Subvault**: `providers/gestdown.py` içinde `BASE` → `https://api.subvault.tv`, `LABEL` → `Subvault (Addic7ed)`. Fallback olarak eski host'u ikinci sırada dene. Test: `tests/test_new_providers.py` fixture'ı.
2. **A1 AnimeKalesi** (yeni dosya `providers/animekalesi.py`): arama indeksi `tum-anime-serileri.html` → `bolumler-…` linki → `altyazib-…` listesi → `indir_bolum-…` → dosya. **Ayrıştırma şeması hazır** (`LavX` provider'ı, MIT): `td/ayazi_indir`, Türkçe karakter katlama, `\d+ sezon` / `\d+ bolum` desenleri.
3. **A2 AltyazıDB kullanıcı API'si**: mevcut `altyazidb.py`'nin yanına `altyazidb_api` varyantı; anahtar varsa API, yoksa Stremio ucu. `trsub.conf: altyazidb_api_key=`.
4. **B3 BSPlayer**: hash + boyut + `imdbId` ile arama (bizde `resolve_imdb_id` var), SOAP `logIn`/`searchSubtitles`, yanıt gzip → SRT. `AppID=BSPlayer v2.72`, `UA=BSPlayer/2.x (1022.12362)`, alt alan adı rotasyonu `s1..s8, s101..s109`.

### Sprint 2 — "arşiv derinliği" (2 gün)
5. **B1 subf2m.co** ve **B2 sub-scene.com**: ikisi de "başlık → ZIP" kalıbı; `sub_scene` şeması hazır (Bazarr+ MIT).
6. **B5 Wyzie**: tek adapter (`providers/wyzie.py`) — `GET /search?id=<imdb|tmdb>&language=tr&season=&episode=&key=`, sonuç `url` + `to=srt`. `source=` ile alt kaynak seçimi konfigüre edilebilir. Anahtar yoksa `SkipProvider`.
7. **B6 TVsubtitles**, **B7 iSubtitles/My-Subs**: aynı kalıp, tek tek.

### Sprint 3 — "boşluk kapatma"
8. **A3 TR Altyazı aggregator**: `providers/traltyazi.py`, Stremio JSON şeması, `altyazidb.py`'nin neredeyse kopyası.
9. **E1 gömülü altyazı çıkarma**: `trsub.conf: extract_embedded=yes`, `ffmpeg -map 0:s:m:language:tur`.
10. **E3 senkron yardımcısı**: menüde `Ctrl+Shift+F` → `sub-fps` / `sub-delay` sihirbazı.

### Yapmayalım (şimdilik)
- **D (stream VTT)**: ayrı, varsayılan kapalı modül; çekirdeğe sokmayalım.
- **C4 OpenAnime / B9 Addic7ed**: token/captcha kırılganlığı.
- **B8 SubDB**: arşiv küçük, hash farklı; sadece "hiçbir şey yoksa" için.

---

## 5. Kod iskeletleri (taslak, canlı test edilmedi)

### 5.1 BSPlayer (hash tabanlı, en yüksek senkron isabeti)

```python
# providers/bsplayer.py  — TASLAK
NAME = "bsplayer"
LABEL = "BSPlayer"
SUBS = [1,2,3,4,5,6,7,8,101,102,103,104,105,106,107,108,109]
SOAP = ('<?xml version="1.0" encoding="UTF-8"?>'
        '<SOAP-ENV:Envelope xmlns:SOAP-ENV="http://schemas.xmlsoap.org/soap/envelope/"'
        ' xmlns:ns1="{url}"><SOAP-ENV:Body>'
        '<ns1:{action}>{params}</ns1:{action}></SOAP-ENV:Body></SOAP-ENV:Envelope>')

def _call(http, action, params, idx=0):
    url = "http://s%d.api.bsplayer-subtitles.com/v1.php" % SUBS[idx % len(SUBS)]
    body = SOAP.format(url=url, action=action, params=params)
    return http.post(url, body, headers={
        "User-Agent": "BSPlayer/2.x (1022.12362)",
        "Content-Type": "text/xml; charset=utf-8",
        "SOAPAction": '"%s#%s"' % (url, action),
    }).body

def search(http, q, cfg):
    token = ...      # logIn: <username></username><password></password><AppID>BSPlayer v2.72</AppID>
    xml = _call(http, "searchSubtitles",
                "<handle>%s</handle><movieHash>%s</movieHash><movieSize>%d</movieSize>"
                "<languageId>tr</languageId><imdbId>%s</imdbId>"
                % (token, q.moviehash or "0", q.filesize or 0, (q.imdb_id or "").replace("tt", "")))
    # <data><item><subID><subName><subLang><subRating><subDownloadLink>
```

`download()`: link `gzip` döner → `gzip.decompress(r.body)`; değilse ham gövde.

### 5.2 subf2m / sub-scene (başlık → ZIP)

```python
# providers/subf2m.py — TASLAK
BASE = "https://subf2m.co"
# 1) GET /subtitles/searchbytitle?query=<başlık>  → /subtitles/<slug>/<yıl>
# 2) film sayfasında dil sütunu "Turkish" olan satırlar → /subtitles/<slug>/turkish/<id>
# 3) detay sayfası → <a href=".../subtitle/<id>.zip">  (ZIP içinde .srt)
```

### 5.3 AnimeKalesi (anime)

```python
# providers/animekalesi.py — TASLAK  (şema: LavX/bazarr-provider-catalog, MIT)
BASE = "https://www.animekalesi.com"
# arama:   GET /tum-anime-serileri.html
#          <td class="bolumler"><a href=".../bolumler-<slug>.html" title="<Seri>">
# bölümler: /bolumler-<slug>.html  (bölüm sayfası)
# altyazı:  /altyazib-<slug>.html → <td class="ayazi_indir"><a href=".../indir_bolum-…"
#            title="<Seri> <Sezon>. Sezon <Bölüm>. Bölüm Türkçe Altyazısı">
# indir:    /indir_bolum-… → <div class="altyazi_indir"><a href="….srt|.ass|.zip">
```

Türkçe karakter katlama (`İ→i, ı→i, ş→s, ğ→g …`) + `normalize()` ile eşleştirme şart; site başlıkları Türkçe büyük/küçük harf duyarlı.

---

## 6. Kayıt ve puanlama tarafında yapılacaklar

`core.PROVIDER_BONUS` önerisi (insan çevirisi > makine çevirisi ilkesi korunarak):

```python
PROVIDER_BONUS = {
    "cache": 20, "altyazidb": 10, "animekalesi": 10, "turkcealtyazi": 8,
    "anizium": 9, "bsplayer": 9, "subvault": 8, "traltyazi": 7,
    "yifysubtitles": 6, "gestdown": 6, "subsource": 6, "subdl": 4,
    "tvsubtitles": 5, "subf2m": 4, "subscene": 4, "wyzie": 4,
    "opensubtitles": 6, "subtitlecat": -2,
}
```

`trsub.conf` yeni anahtarlar:

```ini
#altyazidb_api_key=
#wyzie_api_key=
#bsplayer_enabled=yes        # anonim, anahtarsız
#animekalesi_enabled=yes
#stream_subtitles=no         # D kademesi, varsayılan kapalı
#extract_embedded=no         # E1
```

---

## 7. Test planı (ağ erişimi olan makinede)

1. `python scripts/trsub/backend/trsub.py providers` → yeni kaynaklar listede mi.
2. `python scripts/trsub/backend/trsub.py selftest -c script-opts/trsub.conf` → her host için tek satır durum.
3. Tek tek: `search "Ballerina.2025.1080p.BluRay.x264.AAC5.1-[YTS.MX].mp4" -p <kaynak> --json`
4. Dizi: `search "Severance.S02E07.1080p.WEB.H264-SuccessfulCrab.mkv" -p <kaynak>`
5. Anime: `search "[SubsPlease] Sousou no Frieren - 06 (1080p).mkv" -p animekalesi`
6. `--get 1 --dest /tmp` ile ZIP/gzip/RAR açma, `.srt`/`.ass` çıktı ve `<base>.tr.srt` adlandırması.
7. Fixture testleri: her yeni kaynak için `tests/test_<kaynak>.py` — sahte HTML/XML/SOAP yanıtıyla ayrıştırma, ağ yok.
8. mpv.net Windows'ta uçtan uca (TASKS.md §D senaryosu).

---

## 8. Lisans ve etik notlar

- **Bazarr (GPLv3)** ve **a4kSubtitles (GPL)** kodunu kopyalamak bu projeye GPL bulaştırır. Bu repoda proje geneli lisans beyanı yok — o yüzden **kod kopyalama, davranış/şema oku** yaklaşımı doğru olan.
- **LavX/bazarr-provider-catalog MIT** → ayrıştırma mantığını uyarlamak serbest (atıf ekle: `THIRD_PARTY_NOTICES.md`).
- Site kullanım şartları: AnimeKalesi açıkça "altyazı arşivi" olduğunu söylüyor; Onsraman gibi "başka siteye yüklemeyin" diyen çevirmenlerin dosyaları yine **yalnızca kullanıcının yerel diskine** iner (mevcut ilkemiz).
- API anahtarları `script-opts/trsub.conf` içinde düz metin — `mpv-trsub.zip` paketlenirken bu dosyanın **şablonsuz/anah tarsız** kopyalandığını doğrula (mevcut `tools/package.py` davranışı korunmalı).
- Ölü site klonlarından (subscene.best/cam/vip) uzak dur; kullanıcıya "eski Subscene şifrenizi girin" diyen hiçbir yere yönlendirme yapma.

---

## 9. Kaynakça (erişim: 2026-12-07)

- Bazarr+ Provider Hub kataloğu (74 sağlayıcı, MIT): <https://github.com/LavX/bazarr-provider-catalog>
- Bazarr güncel sağlayıcı listesi + Subvault geçişi: <https://github.com/morpheus65535/bazarr> · <https://github.com/morpheus65535/bazarr/pull/3678>
- BSPlayer SOAP istemcisi (a4kSubtitles): <https://github.com/a4k-openproject/a4kSubtitles/blob/master/a4kSubtitles/services/bsplayer.py>
- BSPlayer Kodi motoru: <https://github.com/realgam3/service.subtitles.bsplayer>
- turkcealtyazi akışı: <https://github.com/bilketay/subTR> · <https://github.com/gorlev/turkcealtyaziorg-stremio-addon> · <https://github.com/aflextr/turkcealtyaziorg-stremio-addon>
- Türkçe odaklı CLI + senkron motoru: <https://github.com/fat1h-ozturk/sub-indir>
- AnimeKalesi altyazı arşivi: <https://animekalesi.com/tum-altyazilar.html>
- AltyazıDB (yeni site + MPV Subfinder + API): <https://altyazidb.com/>
- TR Altyazı Stremio aggregator: <https://tr-altyazi.altyazi.workers.dev/manifest.json>
- Wyzie Subs (aggregator API + kaynak listesi): <https://docs.wyzie.io/subs/sources>
- Subvault (eski Gestdown): <https://www.subvault.tv/>
- Subscene kapanışı ve "sahte geri dönüş" siteleri: <https://subdl.com/blog/post/is-subscene-back>
- Yayın sitesi gömülü altyazı örnekleri: <https://github.com/n0nverba/stremio-tr-sources> · <https://github.com/inadinatv/hdfilmcehwnemi-bot> · <https://github.com/castiel430/CastSinema-Addons>
- AnimeciX API/imzalama: <https://github.com/hasan-ege/animecixnet-stremio-addon-extended> · <https://github.com/KaanAlper/anime-cli>
- Ultimate Smart Subs kaynak matrisi: <https://uss.ezerche.com/>
- turkcealtyazi.org erişim sorunu (Haziran 2026): <https://forum.donanimhaber.com/turkcealtyazi-org-elveda--163594834>
