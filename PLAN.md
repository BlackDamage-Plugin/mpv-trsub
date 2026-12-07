# trsub — Proje Planı

> mpv / mpv.net için otomatik Türkçe altyazı eklentisi. Bu belge: amaç, kapsam, mimari, tasarım kararları,
> fazlar ve riskler. Görev listesi için `TASKS.md`, araştırma notları için `RESEARCH.md`, devralan kişi/ajan için `HANDOFF.md`.

Son güncelleme: 2026-12-07 · Durum: **aktif kaynak envanteri güncellendi; Windows canlı GUI doğrulaması bekliyor**

> **Güncel kapsam:** `cache`, `altyazidb`, `opensubtitles`, `turkcealtyazi`, `subdl`, `subsource`, `subtitlecat` etkin. Kullanıcı talebiyle AniSub/PlanetDP (bakım/statik arşiv) ve Onsraman/Podnapisi (tekrarlanan 403/DNS erişim sorunları) kod kayıtlarından çıkarıldı. SubSource API anahtarı gerektirir ve entegrasyon şu an mock testlidir; canlı endpoint testi yapılmadı. Bu belge içindeki eski sağlayıcı tablo ve canlı test notları tarihsel kayıttır; `README.md` güncel aktif listeyi gösterir.

---

## 1. Amaç

Kullanıcı mpv.net'te bir film / dizi / anime dosyası açtığında:

1. Eklenti **kendiliğinden, arka planda** dosya adından başlık, yıl, sezon/bölüm, kaynak (BluRay/WEB-DL…), çözünürlük, grup, fps çıkarır.
2. **Etkin sağlayıcı kayıtlarını** paralel tarar (anime/dizi paketlerini de bölüm eşleştirerek işler).
3. Sonuçları **siteye göre gruplanmış**, **tam sürüm (release) adlarıyla** ve **uyumluluk puanıyla** listeler.
4. Yeterince iyi eşleşme varsa **hiç sormadan indirir, arşivi açar, videonun yanına `.tr.srt` yazar ve yükler**; yoksa tek tuşla menüden seçtirir.
5. İstenirse bütün sonuçları da indirebilir (CLI `--get`, menüden tek tek).

Kullanıcının somut senaryosu: film/dizi/anime adından çalışan sağlayıcılarda uygun Türkçe altyazıyı bulmak; dizi/anime paketinden doğru bölümü seçmek. Otomatik aramada ulaşılamayan blog kaynakları başarısız diye sunulmaz.

## 2. Kapsam

| | Kapsamda | Kapsam dışı |
|---|---|---|
| Oynatıcı | **mpv.net (Windows)** birincil; mpv (Windows/Linux/macOS) uyumlu | VLC, PotPlayer, Kodi |
| Diller | Türkçe altyazı | Diğer diller (mimari izin verir, sadece sorgu parametresi) |
| Etkin siteler | AltyaziDB, TürkçeAltyazı, OpenSubtitles v3, SubDL, SubSource, SubtitleCat, yerel paket önbelleği | AniSub/PlanetDP/Onsraman/Podnapisi otomatik sağlayıcıları (kullanıcı talebiyle çıkarıldı) |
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
          providers/turkcealtyazi.py  subdl.py  subsource.py  opensubtitles.py
          providers/altyazidb.py  subtitlecat.py  cache.py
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
| Sağlayıcı bonusu | AltyaziDB +10, TürkçeAltyazı +8, SubSource +6, OpenSubtitles +6, SubDL +4, SubtitleCat −2, cache +20 |
| Sadece tarayıcıdan indirilebilir | −50 |

Eşik: `auto_min_score=45` (varsayılan). Pratikte 60+ "aynı sürüm", 45 "doğru film/bölüm ama senkron garanti değil".

## 4. Bileşenler

| Yol | Sorumluluk | Durum |
|---|---|---|
| `scripts/trsub.lua` + `scripts/trsub/main.lua` | mpv auto-load shim; olaylar, Python bulma, paralel arama, OSD/ASS menü, indirme, `sub-add`, log | ✅ Linux Lua harness, shim dahil; gerçek Windows mpv testi burada yok |
| `scripts/trsub/backend/trsub.py` | JSON komut yönlendirme + CLI (`search/parse/selftest/providers`) | ✅ Python unit suite |
| `scripts/trsub/backend/core.py` | HTTP, `parse_media`, `Query`, puanlama, arşiv ve kayıt | ✅ mevcut birim testleri; provider'ların canlı erişimini kanıtlamaz |
| `providers/altyazidb.py` | Stremio uyumlu API | kod mevcut; bu değişiklikte canlı test yok |
| `providers/opensubtitles.py` | Stremio v3 keyless; optional REST v1 | kod mevcut; bu değişiklikte canlı test yok |
| `providers/turkcealtyazi.py` | HTML arama/sayfa/indirme | ağ ve anti-bot durumuna bağlı; bu değişiklikte canlı test yok |
| `providers/subdl.py` | API v1; kişisel ücretsiz anahtar gerekir | kod mevcut; bu değişiklikte canlı test yok |
| `providers/subsource.py` | API v1; kişisel `X-API-Key`, ZIP download | mock contract testleri; gerçek endpoint doğrulanmadı |
| `providers/subtitlecat.py` | arama tablosu → subtitle download | kod mevcut; bu değişiklikte canlı test yok |
| `providers/cache.py` | `trsub_cache/packs/<id>/meta.json` tarama | Lua harness'ta işlev akışı testli |
| `script-opts/trsub.conf` | tüm ayarlar, açıklamalı | ✅ |
| `install-windows.ps1` | kopyalama + Python/7-Zip kontrolü; trsub directory update staging | kaynak incelendi; Windows'ta çalıştırılmadı |
| `installer/mpv-trsub.nsi` | NSIS Windows kullanıcı-seviyesi EXE kaynağı; yalnız trsub kurar, config'i korur | Windows CI'da derleme ve install/uninstall smoke test bekliyor |
| `tools/package.py` + `mpv-trsub.zip` | temiz dosya listesi, SHA-256 manifest ve ZIP CRC doğrulaması | ✅ üretildi ve açma/CRC kontrolü geçti |
| `tests/harness.py` | sahte mp; loader → file-loaded → arama → indirme → menü/Enter → elle arama | ✅ Linux'ta geçti; Windows harness CI'da ayrıca çalışacak |

## 5. Fazlar

### Faz 1 — Çekirdek (TAMAMLANDI)
- [x] Araştırma: site/API envanteri, referans projeler (bkz. RESEARCH.md)
- [x] Backend çekirdeği (HTTP, ayrıştırma, puanlama, arşiv, kaydetme)
- [x] 7 etkin sağlayıcı kaydı (cache dâhil)
- [x] Lua ön yüz (otomatik arama, menü, indirme, yükleme)
- [x] Çevrimdışı testler (sahte HTTP + sahte mpv)
- [x] Ayar şablonu, kurulum betiği, README

### Faz 2 — Canlı doğrulama
- [ ] SubSource hesabında kişisel anahtar oluşturup API arama/indirme akışını gerçek ağda doğrula.
- [ ] Etkin sağlayıcıları Windows mpv.net'te son ZIP ile uçtan uca sınama; altyazının doğru bölüm/senkron ve dosyaya doğru yazıldığını doğrula.
- [ ] TurkceAltyazi için erişim/DoH varyasyonlarını farklı ağda sınama; bot koruması varsa aşmaya çalışma.

### Faz 3 — Dağıtım / genişletme
- [ ] NSIS Windows kurulum EXE'si üret; Windows CI derleme ve smoke testleri geçtikten sonra artifact olarak yayınla.
- [ ] Yeni sağlayıcı eklemeden önce etkinlik, API/HTML sözleşmesi, lisans ve gerçek arama/indirme doğrulaması yap.
- [ ] Çoklu dil desteği (`languages=tr,en`) — mimari hazır.

## 6. Riskler ve azaltma

| Risk | Etki | Azaltma |
|---|---|---|
| TürkçeAltyazı veya başka bir HTML/API şeması değişir | 0 sonuç ya da sağlayıcı hatası | Kaynak başına hata raporu; `trsub.py search --json` ile teşhis; gerçek ağda periyodik sınama |
| Bölgesel DNS/BTK kısıtlaması | Bağlantı başarısız | DoH/proxy ayarı; koruma/CAPTCHA aşılmaz, gerçek hata kullanıcıya gösterilir |
| SubSource anahtarı/API sözleşmesi | Kaynak sonuç vermez | Kişisel anahtar gerekir; adapter yalnız mock testli, canlı arama/indirme CI dışında manuel doğrulanmalı |
| Python yok / PATH'te değil | Eklenti çalışmaz | README kurulum önkoşulu ve OSD uyarısı; `python_path=` ayarı |
| RAR aracı yok | RAR açılamaz | 7-Zip/WinRAR önerisi; yoksa açıklayıcı hata |
| Windows installer uyumsuzluğu / kullanıcı ayarını ezme | Kurulum başarısızlığı veya kayıp ayar | CI'da NSIS derleme + install/uninstall smoke test; mevcut trsub config'i kurulurken/kaldırılırken korunur; gerçek mpv.net GUI testi hâlâ gerekli |

## 7. Başarı kriterleri

1. Ballerina (2025) 1080p BluRay YTS açıldığında ≤ 10 sn içinde Türkçe altyazı otomatik yüklenir (en az bir API anahtarı tanımlıyken).
2. Dizi bölümünde (ör. Severance S02E07) yanlış bölüm asla otomatik yüklenmez (yanlış bölüm −60 kuralı).
3. Anime sezon paketi indirildikten sonra aynı sezonun diğer bölümleri ağ olmadan `cache` sağlayıcısından yüklenir.
4. Herhangi bir site çökse/engellense bile diğerlerinin sonuçları menüde görünür ve hata nedeni yazılır.
