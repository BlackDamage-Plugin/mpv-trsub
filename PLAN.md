# trsub — Proje Planı

> mpv / mpv.net için otomatik Türkçe altyazı eklentisi. Bu belge: amaç, kapsam, mimari, tasarım kararları,
> fazlar ve riskler. Görev listesi için `TASKS.md`, araştırma notları için `RESEARCH.md`, devralan kişi/ajan için `HANDOFF.md`.

Son güncelleme: 2026-12-07 · Durum: **Faz 1 tamamlandı (çevrimdışı doğrulandı), Faz 2 (canlı doğrulama) bekliyor**

---

## 1. Amaç

Kullanıcı mpv.net'te bir film / dizi / anime dosyası açtığında:

1. Eklenti **kendiliğinden, arka planda** dosya adından başlık, yıl, sezon/bölüm, kaynak (BluRay/WEB-DL…), çözünürlük, grup, fps çıkarır.
2. **Türkçe altyazı barındıran tüm siteleri aynı anda** tarar (anime için paket/batch yapılarını da anlayarak).
3. Sonuçları **siteye göre gruplanmış**, **tam sürüm (release) adlarıyla** ve **uyumluluk puanıyla** listeler.
4. Yeterince iyi eşleşme varsa **hiç sormadan indirir, arşivi açar, videonun yanına `.tr.srt` yazar ve yükler**; yoksa tek tuşla menüden seçtirir.
5. İstenirse bütün sonuçları da indirebilir (CLI `--get`, menüden tek tek).

Kullanıcının somut tetikleyici senaryosu: `Ballerina.2025.1080p.BluRay.x264.AAC5.1-[YTS.MX].mp4` için Onsraman çevirisinin BluRay senkronlu
sürümünü otomatik bulmak; dizi/anime için doğru bölümün sezon paketinden çıkarılması.

## 2. Kapsam

| | Kapsamda | Kapsam dışı |
|---|---|---|
| Oynatıcı | **mpv.net (Windows)** birincil; mpv (Windows/Linux/macOS) uyumlu | VLC, PotPlayer, Kodi |
| Diller | Türkçe altyazı | Diğer diller (mimari izin verir, sadece sorgu parametresi) |
| Siteler | turkcealtyazi.org, planetdp.org, SubDL, OpenSubtitles.com, Onsraman (WordPress + OneDrive), Podnapisi, SubtitleCat, yerel paket önbelleği | anisub.co (site kapalı/taşınıyor — yeni adres çıkınca eklenecek), Subsource (API belgesine ulaşılamadı) |
| Bağımlılık | Sadece Python 3.7+ standart kütüphanesi; RAR için 7-Zip/WinRAR/unrar | pip paketleri, derlenmiş bileşen |
| Ağ | Doğrudan HTTPS, HTTP proxy | SOCKS, Cloudflare challenge çözme |

## 3. Mimari

```
 mpv.net ──(file-loaded)──► scripts/trsub/main.lua  (Lua, mpv API)
                                │  her sağlayıcı için ayrı subprocess (paralel, mp.command_native_async)
                                ▼
                      backend/trsub.py  (Python, stdin JSON → stdout JSON)
                                │  providers.get(name).search(http, q, cfg)
                                ▼
          providers/turkcealtyazi.py  planetdp.py  subdl.py  opensubtitles.py
          providers/onsraman.py  podnapisi.py  subtitlecat.py  cache.py
                                │  item[] + score (core.score_item)
                                ▼
          main.lua: sonuçları birleştir → puana göre sırala → OSD/ASS menü
                    Enter/auto → backend "download" → indir → arşiv aç (zip/rar/7z)
                    → doğru .srt'yi seç (bölüm eşleştirme) → <video>.tr.srt yaz
                    → mp.commandv("sub-add", path, "select", title, "tr")
```

### Neden bu yapı?

| Karar | Gerekçe |
|---|---|
| **Lua ön yüz + Python arka uç** | mpv'nin Lua'sında HTTPS/TLS, gzip, zip/rar açma, JSON API'leri yok. Python 3 standart kütüphanesi hepsini çözer; kullanıcı zaten "Add to PATH" ile kurabilir. |
| **Sağlayıcı başına ayrı subprocess** | Siteler paralel taranır (yavaş/engelli bir site diğerlerini bekletmez); bir sağlayıcının çökmesi diğerlerini etkilemez; Lua tarafı `command_native_async` ile UI'yi kilitlemez. |
| **Sadece stdlib** | Kullanıcıya pip/venv anlattırmamak. `urllib`, `zipfile`, `json`, `re`, `subprocess` yeterli. RAR için harici araç (Windows'ta `tar` de denenir). |
| **JSON kontratı stdin → stdout** | Windows'ta komut satırı uzunluğu/kodlama sorunlarından kaçınmak; büyük istekler geçici dosya ile de verilebiliyor (`argv[1]`). |
| **Tek puanlama fonksiyonu (`core.score_item`)** | Tüm sitelerin sonuçları aynı ölçekte karşılaştırılır; "otomatik indir" eşiği siteden bağımsızdır. |
| **Yerel paket önbelleği (`cache` sağlayıcısı)** | Anime/dizi paketleri bir kez indirilince diğer bölümler siteye gitmeden anında gelir (kullanıcının anisub "batch" ihtiyacı). |
| **Sayfayı tarayıcıda aç (`o`) / `browser_only`** | Cloudflare veya OneDrive gibi otomatik indirmenin başarısız olabileceği durumlarda kullanıcı yine de sonucu görebilsin. |

### Backend JSON kontratı

İstek (stdin veya `argv[1]` = geçici dosya yolu):
```json
{"cmd": "search" | "download" | "parse" | "providers",
 "provider": "turkcealtyazi",
 "media": {"path": "...", "filename": "...", "dir": "...", "title": "mpv media-title", "fps": 23.976,
           "duration": 7500.0, "is_url": false, "title_override": "elle girilen başlık (opsiyonel)"},
 "item": { ...search sonucundaki item... },            // sadece download
 "config": { ...trsub.conf anahtarları... },
 "cache_dir": "~~home/trsub_cache (çözülmüş yol)"}
```
Yanıt `search`:
```json
{"ok": true, "provider": "subdl", "label": "SubDL", "status": "ok|skipped|error", "error": "", "note": "",
 "query": {"title": "Ballerina", "year": 2025, "season": null, "episode": null, "release": "...", "source": "bluray", ...},
 "display": "Ballerina (2025)", "results": [item...], "total": 5, "elapsed": 1.9}
```
`item`: `provider, label, id, release, releases[], title, year, author, fps, hi, machine, pack, season, episode, downloads, url, page, note, browser_only, hash_match, score`

Yanıt `download`: `{"ok": true, "path": "<video>.tr.srt", "created": true, "picked": "E05.srt", "kind": "zip|rar|srt", "dest_dir": "...", "files": [...], "pack_cached": true, "elapsed": 3.1}`

### Sağlayıcı arayüzü (`providers/<ad>.py`)
```python
NAME = "ad"; LABEL = "Menüde görünen ad"
def search(http: core.Http, q: core.Query, cfg: dict) -> list[item]
def download(http, item, cfg) -> (bytes, filename)      # zip/rar/7z/srt — core açar ve seçer
# raise core.SkipProvider("API anahtarı yok …") → menüde "atlandı" notu; core.ProviderError → hata satırı
```
`core.Query` alanları: `title, year, season, episode, release, source, resolution, codec, group, fps, tokens, is_anime, abs_episode, path, duration, hash (OpenSubtitles)`.

### Puanlama (core.score_item) — özet
| Sinyal | Puan |
|---|---|
| Sürüm adı birebir | +60 |
| Değilse: token örtüşmesi | +4/token (maks 24) |
| Kaynak ailesi aynı / farklı (BluRay, WEB-DL, WEBRip, HDTV, DVD, CAM…) | +15 / −20 |
| Çözünürlük aynı / farklı | +6 / −4 |
| Grup aynı (YTS, RARBG, SubsPlease…) | +15 |
| Kodek aynı / farklı | +4 / −2 |
| Doğru sezon+bölüm | +25 · yanlış bölüm −60 · paket (doğru sezon) +5 · bölümsüz film sorgusuna dizi sonucu −40 |
| Yıl farkı > 1 | −30 |
| fps uyumu (±0.05) / uyumsuz | +8 / −10 |
| İndirme sayısı | log10 ölçekli, maks +10 |
| İşitme engelli (HI) / makine çevirisi / hash eşleşmesi | −3 / −25 / +40 |
| Sağlayıcı bonusu | TA +8, Onsraman +8, PDP +6, SubDL +4, OS +4, Podnapisi +2, SubtitleCat −2, cache +20 |
| Sadece tarayıcıdan indirilebilir | −50 |

Eşik: `auto_min_score=45` (varsayılan). Pratikte 60+ "aynı sürüm", 45 "doğru film/bölüm ama senkron garanti değil".

## 4. Bileşenler

| Yol | Sorumluluk | Durum |
|---|---|---|
| `scripts/trsub/main.lua` | mpv olayları, Python bulma, paralel arama, OSD/ASS menü, klavye, indirme, `sub-add`, log | ✅ harness'ta uçtan uca doğrulandı |
| `scripts/trsub/backend/trsub.py` | JSON komut yönlendirme + CLI (`search/parse/selftest/providers`) | ✅ |
| `scripts/trsub/backend/core.py` | Http (UA, gzip, proxy, cookie, Cloudflare tespiti), `parse_media`, `Query`, `score_item`, `extract_archive`, `pick_subtitle_files`, `write_subtitle`, OneDrive direkt link, OpenSubtitles hash | ✅ birim testleri geçti |
| `providers/turkcealtyazi.py` | find.php → /mov/ sayfası → `.altyazi-list-wrapper` satırları → `/sub/` sayfası → `POST /ind` | ⚠️ sahte HTML ile test edildi, canlı site doğrulanmadı |
| `providers/planetdp.py` | `/movie/search/?title=` → `#subtable` → `POST /subtitle/download` (`_token`) | ⚠️ aynı |
| `providers/subdl.py` | Resmî API v1 (`api.subdl.com/api/v1/subtitles`) | ✅ API belgesine göre; anahtar yoksa atlanır |
| `providers/opensubtitles.py` | REST API v1, hash + sorgu, login → download | ✅ |
| `providers/podnapisi.py` | `search/old?sXML=1` XML | ✅ (DNS engeli olabilir) |
| `providers/onsraman.py` | WordPress.com public REST → yazı içeriğindeki 1drv.ms linkleri → api.onedrive.com direkt indirme | ⚠️ OneDrive indirmesi test edilemedi |
| `providers/subtitlecat.py` | arama tablosu → `-tr.srt` | ✅ `machine=True` |
| `providers/cache.py` | `trsub_cache/packs/<id>/meta.json` tarama | ✅ |
| `script-opts/trsub.conf` | tüm ayarlar, açıklamalı | ✅ |
| `install-windows.ps1` | kopyalama + Python/7-Zip kontrolü | ✅ (Windows'ta çalıştırılmadı) |
| `tests/harness.py` | lupa ile sahte `mp` modülü; file-loaded → arama → otomatik indirme → menü → Enter → elle arama | ✅ "TÜM TESTLER GEÇTİ" |

## 5. Fazlar

### Faz 1 — Çekirdek (TAMAMLANDI)
- [x] Araştırma: site/API envanteri, referans projeler (bkz. RESEARCH.md)
- [x] Backend çekirdeği (HTTP, ayrıştırma, puanlama, arşiv, kaydetme)
- [x] 8 sağlayıcı
- [x] Lua ön yüz (otomatik arama, menü, indirme, yükleme)
- [x] Çevrimdışı testler (sahte HTTP + sahte mpv)
- [x] Ayar şablonu, kurulum betiği, README

### Faz 2 — Canlı doğrulama (SIRADAKİ)
- [ ] İnternetli ortamda `python trsub.py selftest` ve gerçek aramalar (bkz. TASKS.md T-01…T-06)
- [ ] turkcealtyazi / planetdp HTML seçicilerini canlı sayfaya göre düzelt
- [ ] OneDrive direkt indirme ve RAR akışı
- [ ] Gerçek mpv.net'te uçtan uca: Ballerina BluRay YTS → Onsraman/SubDL eşleşmesi otomatik yüklenmeli

### Faz 3 — Genişletme
- [ ] anisub.co yeni adresinde sağlayıcı (batch pack → bölüm seçimi zaten hazır)
- [ ] Subsource API (anahtar/belge bulunursa)
- [ ] mpv.net menüsüne (`input.conf` `#menu:`) girdiler
- [ ] GitHub release + sürüm numarası, otomatik güncelleme kontrolü (opsiyonel)
- [ ] Çoklu dil desteği (`languages=tr,en` gibi) — mimari hazır

## 6. Riskler ve azaltma

| Risk | Etki | Azaltma |
|---|---|---|
| turkcealtyazi/planetdp HTML değişmiş olabilir | 0 sonuç | Seçiciler tek dosyada; `trsub.py search --json` ile hızlı teşhis; README'de yönerge |
| BTK engeli (turkcealtyazi, opensubtitles.org, bazen podnapisi) | DNS hatası | `proxy=` ayarı, DNS-over-HTTPS önerisi, hata mesajı menüde anlaşılır |
| Cloudflare challenge | HTML yerine doğrulama sayfası | `is_cloudflare_challenge` tespiti → "tarayıcıda aç" notu |
| OneDrive paylaşım linki değişimi | Onsraman indirme başarısız | `browser_only` düşüşü + `o` tuşu ile sayfa |
| Python yok / PATH'te değil | Eklenti çalışmaz | OSD'de açık uyarı, `python_path=` ayarı, kurulum betiği kontrolü |
| RAR aracı yok | Onsraman açılamaz | 7-Zip/WinRAR/unrar/tar sırayla aranır; yoksa açıklayıcı hata |
| Site kullanım koşulları / çevirmen istekleri | Etik | Onsraman "başka yere yüklemeyin" diyor → yalnız yerel kullanım, yeniden dağıtım yok |

## 7. Başarı kriterleri

1. Ballerina (2025) 1080p BluRay YTS açıldığında ≤ 10 sn içinde Türkçe altyazı otomatik yüklenir (en az bir API anahtarı tanımlıyken).
2. Dizi bölümünde (ör. Severance S02E07) yanlış bölüm asla otomatik yüklenmez (yanlış bölüm −60 kuralı).
3. Anime sezon paketi indirildikten sonra aynı sezonun diğer bölümleri ağ olmadan `cache` sağlayıcısından yüklenir.
4. Herhangi bir site çökse/engellense bile diğerlerinin sonuçları menüde görünür ve hata nedeni yazılır.
