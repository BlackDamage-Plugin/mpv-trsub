# trsub — Türkçe altyazı kaynak envanteri (araştırma raporu)

> Sürüm tabanı: **v1.1.5** · Son güncelleme: 2026-12-07
> Bu dosya, "eklenebilecek başka ne var?" sorusunun cevabıdır. **Önce bizde olanlar**, sonra
> **gerçekten eksik olanlar** listelenir. Daha önceki v1.1.1 tabanlı sürümde "aday" diye
> yazılan AnimeKalesi / SubF2M / TVsubtitles / TSDB artık **gemide**; o yüzden buradan çıkarıldı.

---

## 0. Dürüst doğrulama sınırı

Bu sandbox'ta dışa açılan TLS yok (yalnız `api.github.com`). Bu yüzden:

- ✅ **Doğrulanan:** resmî dokümanlar (`altyazidb.com/api-docs.php` v1.7.0), üçüncü taraf kaynak
  kodlar (Bazarr sağlayıcı kataloğu JSON'u, `magnumpv/subfinder` Lua kodları), topluluk
  tartışmaları (Ekşi Sözlük, r/WeebTurks, Sinetech forumu), GitHub aramaları.
- ⚠️ **Doğrulanamayan:** gerçek siteden canlı HTML/API yanıtı, gerçek indirme akışı. Aşağıdaki
  her satırda "kanıt seviyesi" yazıyor. Kanıt seviyesi D olanlar **tahmin**tir, koda öyle girmez.

---

## 1. Bizde olanlar (v1.2.2 — bunları tekrar önerme)

| # | Sağlayıcı | Tür | Anahtar | Not |
|---|---|---|---|---|
| 1 | `cache` | yerel paket önbelleği | — | indirilen sezon paketlerinin diğer bölümleri |
| 2 | `altyazidb` | Stremio JSON ucu (`altyazidb.online`) | yok | film/dizi/anime, paketten bölüm çıkarma |
| 3 | `altyazidb_api` | **resmî REST API v1** (`altyazidb.com/api/v1`) | **evet (ücretsiz)** | **v1.1.5'te eklendi** — fps, süre, PAKET, AI/forced bayrakları |
| 4 | `thesubtitledb` | TSDB API | yok | IMDb tabanlı, insan çevirisi |
| 5 | `opensubtitles` | Stremio v3 / REST v1 | opsiyonel | XML-RPC ucu **Ocak 2026'da öldü**, kullanmıyoruz |
| 6 | `turkcealtyazi` | HTML scraper | yok | v1.1.5: IMDb nokta atışı + `/filtre.php` yedeği |
| 7 | `yifysubtitles` | HTML scraper | yok | film ağırlıklı |
| 8 | `gestdown` | JSON API | yok | Addic7ed aynası, dizi |
| 9 | `anizium` | özel API | paket oturumu | anime, VTT→SRT |
| 10 | `subdl` | REST API | evet (ücretsiz) | |
| 11 | `subsource` | REST API | evet (kişisel) | deneysel |
| 12 | `subtitlecat` | HTML scraper | yok | MT etiketli |
| 13 | `subf2m` | HTML scraper | yok | film/dizi |
| 14 | `tvsubtitles` | HTML scraper | yok | dizi |
| 15 | `animekalesi` | HTML scraper | yok | anime |

**Kapsam dışı bırakılanlar (bilinçli):** `turkcealtyazi.org` bazı ağlarda DNS engelli,
`sub-scene.com` Cloudflare/Anubis istiyor, turkcealtyazi + subdl + subsource gibi anahtarlı
olanlar kullanıcı anahtarı istiyor. Backend **stdlib-only** olduğu için cloudscraper/Anubis
çözen siteler buraya giremez (tarayıcıya devretme seçeneği `browser_only` ile var).

---

## 2. Bu turda uygulananlar (v1.1.5)

### 2.1 Resmî AltyaziDB API — `providers/altyazidb_api.py`
Resmî doküman: <https://altyazidb.com/api-docs.php> (API v1.7.0). Kanıt: **A** (resmî doküman)
+ **A** (üç bağımsız uygulama: `magnumpv/subfinder`, `MrDiavelin/subpool`, Bazarr v1.6.3-beta.46).

Kazanç, anahtarsız adaptöre göre:
- `fps` ve **`duration`** → indirilen altyazının hangi video sürümüne ait olduğu bilgisi.
- `episode="PAKET"` / `is_package` / `episode_range` → sezon paketi gerçekten işaretli geliyor.
- `ai_ceviri` (makine çevirisi → `machine` bayrağı, puanlamada −25), `forced`, `foreign_parts`,
  `hearing_impaired` → var olan `hi`/`machine` altyapısına doğrudan bağlandı.
- `translator`, `uploader`, `translator_note`, `downloads`, `versions[].file`.
- `archive_url` (ZIP/RAR) ayrımı → RAR/7z açma zaten `core.extract_archive` içinde var.

Anahtar akışı: `altyazidb.com` → giriş yap → Profil → **"Geliştirici API"** sekmesi → yeni anahtar →
`trsub.conf: altyazidb_api_key=...`. Anahtar yoksa sağlayıcı `SkipProvider` ile **sessizce**
atlanır; davranış değişmez. Hata durumunda (401/403/429) menüde tek tıkla anahtar girişi açılır.

### 2.2 `duration` tabanlı senkron sinyali — `core.score_item`
mpv `duration` bildiriyorsa ve altyazı kaydı kendi video süresini veriyorsa:
±2 sn → **+12**, ±6 sn → +4, >30 sn → **−6**. Yalnız süre bilgisi veren kaynaklarda etkili,
yani mevcut kaynakların puanı değişmiyor.

### 2.3 turkcealtyazi.org arama zinciri güçlendirildi
Eski akış tek yoldu (`find.php?find=<başlık yıl>`), yanlış filme yönlendiğinde tükeniyordu. Yeni
sıra:
1. **IMDb ID ile nokta atışı** — `find.php?cat=sub&find=tt1234567`. Ad/yıl uyuşmazlığı derdi biter.
2. Başlık (+yıl) araması — eski davranış.
3. **`/filtre.php`** — yıl + film/dizi tipi filtreli gelişmiş arama; yeniden adlandırılmış dizilerde
   ve Türkçeleştirilmiş başlıklarda kurtarıcı. (`magnumpv/subfinder`'daki aynı yaklaşım.)

---

## 3. Gerçekten eksik olanlar — sıralı aday listesi

### Kademe A — TR'ye özgü, öncelikli

| Aday | Ne verir | Anahtar | Kanıt | Zorluk |
|---|---|---|---|---|
| **A1. anisub.co** | **Sadece anime** TR altyazı arşivi; r/WeebTurks'te "tek anime altyazı sitesi" diye öneriliyor, Discord destekli | ? | **B** (topluluk) | Düşük-orta (HTML, yapısı bilinmiyor) |
| **A2. Subvault** (`api.subvault.tv`) | Gestdown'un yerini alan servis; Bazarr release notlarında geçiyor | yok | **B** (Bazarr notları) | Düşük (JSON) |
| **A3. BSPlayer SOAP** | Dosya **hash + boyut** ile arama → en yüksek senkron isabeti olan yöntem; `languageId=tur` | yok | **A** (Bazarr provider kodu) | Orta (SOAP zarfı) |
| **A4. OpenSubtitles.com resmî REST** (`/api/v1`) | Kişisel anahtarla arama+indirme; v3 anahtarsız uçtan daha geniş filtre | evet | **A** (doküman) | Düşük (zaten `opensubtitles.py` var, ikinci yol) |

### Kademe B — Çok dilli arşivler, TR içeren

Aynı desen: başlık sayfası → dil satırı → ZIP. Tek şablonla 4 site:

| Aday | Domain | Not | Kanıt |
|---|---|---|---|
| **B1. iSubtitles** | `isubtitles.org` | başlık + dil sayfası → ZIP | **A** (Bazarr kodu) |
| **B2. My-Subs** | `my-subs.co` | dizi + film, anahtarsız | **A** |
| **B3. Moviesubtitles** | `moviesubtitles.org` | yalnız film | **A** |
| **B4. Sub-Scene** | `sub-scene.com` | Subscene klonu; **Cloudflare/Anubis** var → muhtemelen sadece `browser_only` | **A** (kod) / site engeli |

### Kademe C — Anime derinliği

| Aday | Ne verir | Kanıt |
|---|---|---|
| **C1. AnimeTosho / AnimeTosho.xyz** | Anime sürümlerinin **içine gömülü** TR altyazılar; JSON feed + torrent/attachment. Torrent tarafı telif riski, sadece `animetosho.xyz` JSON'u güvenli | **A** (Bazarr kodu) |
| **C2. Tsukihime anime API** | Anime altyazı API'si; TR kapsamı belirsiz | **B** |

### Kademe D — Site değil, "altyazı üretme/çıkarma" (boşluğu kapatır)

Bunlar yeni arşiv değil; **hiç Türkçe altyazı bulunamadığında** devreye girer.

| Aday | Ne yapar | Kanıt |
|---|---|---|
| **D1. Gömülü altyazı çıkarma** | `ffmpeg -map 0:s:m:language:tur -c:s srt out.srt`. MKV/MP4 içinde TR altyazı varsa internet gerekmez. **En yüksek getirili, en düşük riskli iş.** | **A** (standart ffmpeg) |
| **D2. Whisper ASR** | Hiç TR altyazı yoksa sesi yazıya döker. Ağır (model indirme), opsiyonel ve kullanıcı onaylı olmalı | **A** (Bazarr `whisperai`) |
| **D3. Vyzie agregatörü** | `sub.wyzie.io`, ücretsiz anahtar, `language=tr`; birden çok kaynağı tek uçta toplar | **B** |

### Kademe E — Okunacak, kopyalanmayacak repolar

| Repo | Lisans | Neden bakılır |
|---|---|---|
| `magnumpv/subfinder` | **MIT** | mpv için Lua altyazı eklentisi; AltyaziDB/SubDL/SubSource/OpenSubtitles akışı, IMDb→TMDB çözümleme, `block_ai` seçeneği. **UI/UX referansı.** |
| `LavX/bazarr-provider-catalog` | **MIT** | 74 sağlayıcının URL/parse şeması; yeni scraper yazarken ilk bakılacak yer |
| `morpheus65535/bazarr` | GPL-3.0 | davranış okunur, kod alınmaz |
| `a4k-openproject/a4kSubtitles` | GPL-3.0 | aynı |
| `MrDiavelin/subpool` | kaynak açık | Stremio pool'ları: AltyaziDB + Gestdown + TSDB |
| `fat1h-ozturk/sub-indir` | MIT | CLI aracı; turkcealtyazi + BSPlayer + Podnapisi birleşimi, gömülü çıkarma |

---

## 4. Ölü / eklemeyelim listesi

| Kaynak | Durum |
|---|---|
| **planetdp.org** | **Kalıcı kapalı.** En iyi anime TR arşiviydi, "yerini alacak site yok" (r/WeebTurks) |
| **diziwatch** | kapalı |
| **subscenter.org** | 2023-12'den beri kesintili/tükenmiş; 2026-05 uptime kontrolü "up" dese de TR topluluğu ölü sayıyor |
| **OpenSubtitles.org XML-RPC** | Ocak 2026'da kapatıldı → yalnız `.com` REST |
| **turkcealtyazi.org** | Site 2026-04'ten beri sık sık erişilemez (BTK/DNS); sağlayıcı **kalıyor** ama kullanıcıya uyarı gösteriliyor |
| **Stream kazıyıcılar** (diziwatch/dizibox türevleri) | VTT'ler oynatıcıya bağlı, aranabilir arşiv değil; ayrıca telif riski yüksek |
| **tr-altyazi.altyazi.workers.dev** | erişilemez, kaynak reposu yok |
| **Podnapisi** | TR içerik çok az, mevcut sağlayıcılarla örtüşüyor |

---

## 5. Önerilen sıra (bir sonraki turlar)

1. **D1 — gömülü TR altyazı çıkarma** (ffmpeg). Risksiz, anahtarsız, tamamen yerel. En yüksek getiri.
2. **A3 — BSPlayer hash araması.** Hash eşleşmesi `score_item`'daki `hash_match=+40` yolunu ilk kez
   gerçekten kullanır; senkron şikâyetlerini bitirir.
3. **A1 — anisub.co.** Animenin tek gerçek TR arşivi; Anizium + AnimeKalesi'nin boşluklarını kapatır.
4. **A2 — Subvault.** Gestdown ölürse yedek; JSON olduğu için çok ucuz.
5. **B1-B3 — iSubtitles / My-Subs / Moviesubtitles.** Tek şablonla 3 site.
6. **D2 — Whisper.** Yalnız kullanıcı onaylı, "hiç sonuç yok" durumunda; model indirme maliyeti var.
7. **C1 — AnimeTosho.xyz JSON.** Yalnız gömülü altyazı çıkarma ile birlikte anlamlı.

---

## 6. Kaynakça (erişim: 2026-12-07)

- AltyaziDB resmî API dokümanı v1.7.0 — <https://altyazidb.com/api-docs.php>
- `magnumpv/subfinder` (MIT) — `scripts/subfinder/providers/{altyazidb,turkcealtyazi}.lua`
- `LavX/bazarr-provider-catalog` (MIT) — `catalog.json`, 74 sağlayıcı; `tur` bildirenler filtrelendi
- Bazarr sürüm notları — Subvault geçişi + v1.6.3-beta.46 AltyaziDB sağlayıcısı
- `MrDiavelin/subpool` — AltyaziDB'nin ücretsiz havuz olarak listelenmesi
- r/WeebTurks — TR topluluğunun fiilen kullandığı kaynaklar (turkcealtyazi, anisub, animekalesi, openanime, animecix)
- Ekşi Sözlük `turkcealtyazi.org` başlığı — kesinti geçmişi
- Sinetech forumu (2026-05) — AltyaziDB lansman duyurusu, Stremio eklentisi, API kaydı
