# trsub — Görev Listesi

> **Durum notu (2026-12-07):** Aşağıdaki D- ve T- kayıtları tarihsel geliştirme günlüğüdür. `anisub`, `planetdp`, `onsraman`, `podnapisi` sağlayıcıları güncel kayıt defterinden/varsayılanlardan çıkarıldı; eski kod yolları artık mevcut değildir. Güncel etkin kaynaklar ve doğrulama sınırları için `README.md`, `PLAN.md` ve `HANDOFF.md`'ye bakın. SubSource mock testlidir, canlı doğrulanmamıştır. NSIS EXE kaynağı/CI workflow'u artık Windows'ta derleniyor ve kurulum/kaldırma smoke testi geçiyor (v1.3.1–v1.3.4).

Durum sözlüğü: ✅ tamam · 🔶 çevrimdışı doğrulandı, canlı test bekliyor · ⬜ yapılmadı · ❌ iptal/engel
Öncelik: **P0** çalışması için şart · **P1** önemli · **P2** iyileştirme

Son güncelleme: 2026-12-08

---

## A. Tamamlananlar

| ID | Görev | Durum | Doğrulama |
|---|---|---|---|
| D-01 | Kullanıcının Ballerina (2025) BluRay YTS için Türkçe altyazı bul | ✅ | Onsraman OneDrive linki teslim edildi (RESEARCH.md §1) |
| D-02 | Türkçe altyazı sitelerinin envanteri ve API/HTML akışları | ✅ | RESEARCH.md |
| D-03 | Mimari karar: Lua ön yüz + Python stdlib arka uç, sağlayıcı başına subprocess | ✅ | PLAN.md §3 |
| D-04 | `core.py`: Http (UA, gzip, proxy, cookie, yönlendirme, Cloudflare tespiti) | ✅ | sahte HTTP testleri |
| D-05 | `core.parse_media`: başlık/yıl/SxxEyy/1x05/anime `[Grup] Ad - 05`/klasör yedeği/sayısal başlık/fps/süre | ✅ | `trsub.py parse` örnekleri |
| D-06 | `core.score_item` puanlama + `PROVIDER_BONUS` | ✅ | birim test; değerler PLAN.md §3 |
| D-07 | `core.extract_archive` (zip yerleşik; rar/7z için 7z/unrar/WinRAR/tar), iç içe arşiv, `pick_subtitle_files` bölüm eşleştirme, `write_subtitle` (`<video>.tr.srt`, çakışmada `.tr.<etiket>.srt`) | ✅ | birim test (zip); rar araçsuz test edilemedi |
| D-08 | Sağlayıcı: turkcealtyazi | 🔶 | sahte HTML (film + dizi satırları, Paket) |
| D-09 | Sağlayıcı: planetdp | 🔶 | sahte HTML |
| D-10 | Sağlayıcı: SubDL (API v1) | 🔶 | sahte JSON; anahtar yoksa `SkipProvider` |
| D-11 | Sağlayıcı: OpenSubtitles.com (hash + sorgu, login token önbelleği) | 🔶 | sahte JSON |
| D-12 | Sağlayıcı: Podnapisi (XML) | 🔶 | sahte XML |
| D-13 | Sağlayıcı: Onsraman (WP REST + OneDrive) | 🔶 | sahte JSON; OneDrive indirilemedi (sandbox) |
| D-14 | Sağlayıcı: SubtitleCat (`machine=True`) | 🔶 | sahte HTML |
| D-15 | Sağlayıcı: yerel paket önbelleği | ✅ | harness: E05 cache'ten otomatik yüklendi |
| D-16 | `trsub.py` JSON modu + CLI (`search/parse/selftest/providers`, `--get`, `--json`) | ✅ | çalıştırıldı |
| D-17 | `main.lua`: otomatik arama, paralel subprocess, OSD, ASS menü (gruplu), klavye, indirme, `sub-add`, elle arama, log | ✅ | `tests/harness.py` "TÜM TESTLER GEÇTİ" |
| D-18 | `script-opts/trsub.conf` açıklamalı şablon | ✅ | — |
| D-19 | `install-windows.ps1` | ✅ | Windows'ta çalıştırılmadı (sandbox Linux) |
| D-20 | README.md (kurulum, kullanım, sorun giderme, yeni site şablonu) | ✅ | — |
| D-21 | Hata düzeltmeleri: TA negatif dilim, TA satır segmenti, Onsraman dosya adı yakalama, Lua for-değişkeni, harness preload | ✅ | testler yeşil |

## B. Güncel takip

| Görev | Durum |
|---|---|
| A-01 Sistem kontrolü ekranı (Python/FFmpeg/arşiv/motorlar/disk/yazma izni, anlaşılır çözüm satırları) | ✅ `cmd_system_check` + Ayarlar > Sistem kontrolü + `trsub.py syscheck` CLI |
| A-02 Ayrıntılı eşitleme paneli (seçili altyazı, ses izi, gecikme/pozisyon, aşama, denenen motorlar, sonuç, süre) | ✅ "Eşitleme durumu" menüsü (uosc) + Tab paneli (ASS yedeği) + `trsub-status` |
| A-03 Altyazı uyum açıklaması (sürüm/kaynak/bölüm/fps/süre satırları + "senkron garantisi değildir") | ✅ `core.release_fit` + sonuç satırı/`En iyi eşleşme` uyum etiketi |
| A-04 Dosya koruması incelemesi (üzerine yazma yok, aynı içerik tekrar yazılmaz, bilgilendirme) | ✅ `write_subtitle_info` + `protection`/`same_content`/`overwrite_protected` alanları |
| A-05 Görüntü profilleri (orijinal / sığdır / doldur / uzat tek yerden) | ✅ `crop_stretch.set_profile` + Ayarlar > Görüntü profili (W/E/C tuşları korundu) |
| A-06 Altyazı görünümü paneli (boyut, renk, kenarlık, konum, ASS stilini koru, gizle) | ✅ Ayarlar > Altyazı görünümü |
| A-07 Gece sesi / diyalog (hafif/orta/güçlü sıkıştırma + orijinal sese dönüş) | ✅ Ayarlar > Gece sesi ve diyalog |
| A-08 Akıllı sonraki bölüm (doğru sıra, görünür bildirim, otomatik geçiş sayacı, iptal) | ✅ `cmd_next_episode` (en yakın sonraki bölüm) + `next_episode_auto` |
| A-09 İki altyazı aynı anda (TR altta · EN üstte, iz seçimi, konum takası) | ✅ `secondary-sid` + Ayarlar > İki altyazı |
| A-10 Sahne işaretleri (zamanı kaydet, atla, sil) | ✅ `trsub_extras.json` bookmarks + Ayarlar > Sahne işaretleri |
| A-11 İntro/jenerik atlama (elle aralık, bölüm işaretinden algılama, otomatik atlama) | ✅ Ayarlar > İntro / jenerik atlama (`intro_skip_auto`) |
| A-12 İzleme geçmişi + favoriler + kaldığın yerden devam | ✅ Ayarlar > İzleme geçmişi ve favoriler |
| Yeni özelliklerin gerçek Windows/mpv.net oturumunda uçtan uca doğrulanması (gece sesi, çift altyazı, intro, işaretler) | Açık; sandbox'ta libmpv GUI yok, kullanıcı testi gerekiyor |
| `±0.1 sn` hassas kaydırma ve geçen süre sayacının Windows'ta doğrulanması | Açık (önceki turdan devreden kullanıcı doğrulaması) |
| v1.3.1–v1.3.4 EXE+ZIP'in CI'da üretilip yayınlanması | ✅ Tamam (2026-12-08); `v1.3.4` varlıkları `mpv-trsub-setup-1.3.4.exe`, `mpv-trsub-1.3.4.zip`, `mpv-trsub.zip` |
| SubSource auth/search/download akışını kişisel API anahtarıyla gerçek serviste doğrula | Açık; yalnız mock test var |
| Etkin sağlayıcıların erişim/arama durumunu internetli Windows ortamında tek tek doğrula | Açık; sandbox dış ağı TLS EOF veriyor |
| NSIS script'ini Windows compiler ile derle; EXE kurulum/kaldırma testini yap | ✅ Tamam (2026-12-08); CI `Smoke-test EXE install and uninstall` adımı yeşil |
| Gerçek mpv.net'te EXE üzerinden auto-load testi (kullanıcı tarafı) | Açık; kullanıcı doğrulaması gerekiyor |
| Sürüm numarası tek kaynaktan gelsin, yanlış numara yayınlanamasın | ✅ Tamam (2026-12-08); `installer/mpv-trsub.nsi` → `tools/version.py`; workflow girdisi boş = NSI'den okunur, uyuşmazlıkta iş patlar. v1.3.3 yanlış numarayla çıkmıştı, **v1.3.4** olarak düzeltildi (v1.3.3 notu "eski" işaretli) |
| `mpv-trsub.zip` içeriğini güncel koddan üret; silinen adapter'ların girmediğini doğrula | Tamam; SHA-256 manifest ve ZIP CRC kontrolü var |
| Bundled uosc için lisans/atıf ve mpv entry-point dosyalarını pakete dahil et | Tamam; LGPL kopyası, NOTICE ve `scripts/uosc.lua` eklendi |
| Menüdeki ölü butonlar (`Sıradaki sonucu dene`, `Film / dizi ara…`, yerel altyazı satırı) | Tamam (2026-12-08); Lua 5.1 ileri bildirim hatası + `S.tried` sıfırlanmaması + arama dönüşünde `update-menu` düzeltildi; `tests/test_uosc_menu_dead_buttons.py` |
| Sağ tık araç şeridi (README'de belgelenen 9 buton) | Tamam (2026-12-08); `trsub-tools-open` + `TrsubHoldButton` sağ tık bağlaması; `tests/test_tool_strip.py` |
| Gerçek Windows mpv.net'te sağ tık şeridi ve menü tıklamalarının canlı doğrulanması | Açık; sandbox yalnız sahte mpv ile doğruluyor |
| Kullanıcıya gösterilen dış bağlantıların canlı doğrulanması | Tamam (2026-12-08); `altyazidb.com/profil` 404 ve `x.anizium.co` 500 idi, düzeltildi; `tests/test_dead_links.py` (`TRSUB_ONLINE=1` ile gerçek HTTP kontrolü) |

## C. Tarihsel görev günlüğü (eski durumlar; güncel yapılacaklar değildir)

Aşağıdaki tablolar proje geçmişindeki test kayıtları ve eski fikirlerdir; kaynakların şu an çalıştığına veya eski dosyaların hâlâ mevcut olduğuna dair kanıt sayılmaz.

### Eski P0 kayıtları (2026-12-07 öncesi)

| ID | Görev | Durum | Sonuç / Not |
|---|---|---|---|
| T-01 | `selftest` çalıştır | ✅ | Python 3.11.9, `7z.exe`, `tar.exe` hazır; `turkcealtyazi.org`, `planetdp.org`, `api.opensubtitles.com`, `subtitlecat.com` 200; `podnapisi.net` DNS engelli (BTK); `wordpress.com` 403 anti-bot; SubDL/OS anahtarı henüz girilmedi |
| T-02 | turkcealtyazi canlı arama | ✅ | Düzeltmeler yapıldı (`_pick_page` regex/TV dizisi/sidebar filtresi, rastgele film yönlendirme kontrolü, `class="altyazi-list-wrapper"` gövde dilimi, `ripdiv` sürüm/grup öne çıkarma). `Severance S02E07` (43p), `The Dark Knight RARBG` (54p), `Breaking Bad S05E01` (42p, PAKET) doğrulandı; `Ballerina (2025)` sayfasında sitede henüz altyazı yok |
| T-03 | turkcealtyazi indirme | ✅ | `POST /ind` ZIP → `.srt` doğrulandı (`Severance S02E07` 24 KB, `Breaking Bad S05E01` 21 dosyalı paket → doğru bölüm + 16 bölüm önbelleğe alındı, `S05E02` cache'ten 0.0s / 91p) |
| T-04 | planetdp canlı arama + indirme | ❌ | Site 2026 itibarıyla kapanmış ve salt-okunur statik arşive dönüşmüş (`href="/"`). `planetdp.py` bunu algılayıp `SkipProvider` ile temizce atlıyor |
| T-05 | SubDL + OpenSubtitles gerçek anahtarla | ⬜ | `trsub.conf`'a ücretsiz API anahtarları eklenince test edilecek (özellikle Ballerina 2025 gibi yeni filmler için en güçlü kaynaklar) |
| T-06 | Onsraman OneDrive | ❌ | `public-api.wordpress.com` ve `onsraman.wordpress.com` Automattic Hashcash tarayıcı doğrulaması (403) arkasında; OneDrive `api.onedrive.com` uç noktası `migratedtospo=true` paylaşımlarında 401 dönüyor. `onsraman.py` bunu algılayıp doğrudan tarayıcı arama linkini gösteriyor |
| T-07 | Gerçek mpv.net uçtan uca | ✅ | `C:\Program Files\mpv.net\libmpv-2.dll` ile canlı test geçti (3.01 sn): Windows `subprocess` `stdin_data` boş gittiği yakalanıp `main.lua` `%TEMP%\trsub_req_*.json` dosya IPC'sine geçirildi → `Severance S02E07` otomatik indi (`24 KB` `.tr.srt`), `sub-add` (`[trsub] OpenSubtitles`) seçildi, `trsub-menu` + `trsub-search "Ballerina 2025"` (15 sonuç) ve `trsub.log` doğrulandı |
| T-08 | Windows ayrıntıları | ✅ | `python` + `libmpv-2.dll` + `7z.exe` + `TEMP` IPC doğrulandı (`mpv` konsolsuz çalışırken `CREATE_NO_WINDOW` kullandığı için `python` pencere çıkarmaz; `pythonw` gerekmez) |

Not: Anahtarsız Stremio altyapısı eklendi (`core.resolve_imdb_id` Cinemeta + IMDb Suggest, `core.write_subtitle` otomatik `.ass`/`.vtt` tespiti):
- **AltyaziDB** (`providers/altyazidb.py`): anahtarsız film, dizi, Onsraman ve anime paket desteği canlı doğrulandı (`Ballerina 2025` Onsraman `.tr.srt`, `Sousou no Frieren E06` `.tr.ass`, `Solo Leveling S02E03`).
- **OpenSubtitles v3** (`providers/opensubtitles.py`): anahtar girilmediğinde otomatik olarak anahtarsız `opensubtitles-v3.strem.io` kullanır; `fpsMilli` (`23.976` vb.) ve `season`/`episode` alanları eklendi (`Ballerina 2025` 4 TR `fps:23.976`, `Severance S02E07` 72p, `Sousou no Frieren E06` 64p `[SubsPlease]`).
- **AniSub** (`providers/anisub.py`): `Kitsugi-Beta` `AniSubSubtitleClient` mantığıyla eklendi; şu an OpenAnime taşınmasında olduğundan `SkipProvider` ile atlar, açılınca (veya `anisub_base_url=` ile) otomatik devreye girer.
- **SubtitleCat** (`providers/subtitlecat.py`): canlı HTML link ve URL kodlama düzeltildi (`Ballerina 2025` 8 sonuç + 56 KB `.srt`).
- **Podnapisi** (`providers/podnapisi.py`): DNS engelinde `SkipProvider` ile sessizce atlama (T-10) eklendi.
- **7z / ZIP çıkarma**: `7z.exe` ile canlı `.7z` açma, doğru bölüm seçme, `.tr.ass` kaydetme ve üstüne yazmama testleri geçti.
- **mpv.net kurulumu**: `%APPDATA%\mpv.net` içine kuruldu ve `selftest` doğrulandı.

### P1 — Sağlamlaştırma

| ID | Görev | Not |
|---|---|---|
| T-10 | Podnapisi: DNS engeli halinde sessizce atla, kullanıcıyı spam'leme | `friendly_url_error` + tek satır not |
| T-11 | Cloudflare tespitinde sağlayıcı notuna "tarayıcıda bir kez aç" ekle (TA/PDP) | `core.is_cloudflare_challenge` mevcut |
| T-12 | OpenSubtitles hash eşleşmesi varsa menüde `★hash` rozeti | `hash_match` alanı var, Lua'da gösterilmiyor |
| T-13 | Paket indirme sonrası "N bölüm önbelleğe alındı" OSD'si | `pack_cached` dönüyor, mesaj eklenmeli |
| T-14 | `auto_download=ask` modunda menünün sonuç sayısına göre otomatik boyutlanması, çok uzun release adlarını kısaltma | `max_rows`, `font_size` var |
| T-15 | Zaman aşımı: `search_timeout` dolunca gelen kısmi sonuçları göster (şu an sağlayıcı bazlı) | Lua tarafı |
| T-16 | Lua'da `mp.command_native_async` doğrulaması | ✅ Gerçek `libmpv-2.dll` ile doğrulandı |
| T-17 | `tests/`: sahte HTTP sağlayıcı testini (`/tmp/provtest.py` içeriği) kalıcı olarak `tests/test_providers.py` yap | sandbox'ta kayboldu; sahte yanıtlar RESEARCH.md'den yeniden üretilebilir |
| T-18 | `py_compile` + `luacheck` CI (GitHub Actions) | opsiyonel |

### P2 — Genişletme

| ID | Görev | Not |
|---|---|---|
| T-20 | anisub.co yeni adresi (OpenAnime) açılınca `providers/anisub.py` | README'de şablon; `pack=True` + `season` ver, gerisi hazır |
| T-21 | Subsource sağlayıcısı | `api.subsource.net` belgesine ulaşılamadı; tarayıcı DevTools ile uç noktaları çıkar |
| T-22 | mpv.net menü girdileri (`input.conf` → `#menu: Altyazı > Türkçe altyazı ara`) | `script-binding trsub/menu` |
| T-23 | Çoklu dil (`languages=tr,en`) | `Query`'ye `lang` ekle, sağlayıcılarda parametreleştir |
| T-24 | Sürümleme + GitHub release zip + değişiklik günlüğü | — |
| T-25 | Senkron kaydırma yardımcıları (fps dönüştürme 25↔23.976) | `sub-fps` ile mpv zaten yapabiliyor; menüden kısayol |

## D. Tarihsel elle test senaryosu (Windows / mpv.net)

1. Kurulum betiğini çalıştır → "Kurulum tamam" görmeli. `%APPDATA%\mpv.net\scripts\trsub\main.lua` ve `backend\` var mı kontrol et.
2. `trsub.conf`'a `debug=yes` ve varsa API anahtarlarını yaz.
3. `Ballerina.2025.1080p.BluRay.x264.AAC5.1-[YTS.MX].mp4` aç → 10 sn içinde "✓ Türkçe altyazı yüklendi: [Onsraman|SubDL|…]" beklenir; altyazı menüsünde (`j`) "[trsub] …" başlıklı iz görünmeli; yanında `Ballerina.2025.1080p.BluRay.x264.AAC5.1-[YTS.MX].tr.srt` oluşmalı.
4. `Ctrl+T` → gruplu liste; `↓`/`↑` seçim; `o` → tarayıcı açılmalı; `Enter` → farklı sürüm indirilince `.tr.<etiket>.srt` olarak yanına eklenmeli (ilkinin üzerine yazmamalı).
5. Bir dizi bölümü aç (`Severance.S02E07.1080p.WEB.H264-SuccessfulCrab.mkv`) → yanlış bölüm yüklenmemeli; paket seçildiyse doğru bölüm çıkmalı; ardından S02E08'i aç → "Yerel paket önbelleği"nden gelmeli.
6. Anime (`[SubsPlease] Sousou no Frieren - 06 (1080p).mkv`) → başlık "Sousou no Frieren", bölüm 6; menüde sezon paketleri görünmeli.
7. Fragman (<5 dk) aç → otomatik arama yapmamalı (`min_duration`).
8. Türkçe altyazısı gömülü bir dosya aç → "zaten Türkçe altyazı var" ile aramamalı (`skip_if_tr_exists`).
9. Python'u PATH'ten çıkar → OSD'de anlaşılır uyarı; `python_path=` ile düzelmeli.
10. `%APPDATA%\mpv.net\trsub.log` içinde her sağlayıcı için `status n sonuç t s` satırları olmalı.

## Küçük temizlik adayları (2026-12-08 taraması)

- Ölü yardımcı fonksiyonlar (hiç çağrılmıyor): `night_audio_items`, `bookmark_items`, `intro_items`, `set_sub_appearance` — özellikleri mpv tarafına (input.conf) taşındıktan sonra kalmış. Silinmesi davranışı değiştirmez.
- `mpv-trsub.zip` / `mpv-trsub-1.3.4.zip` repoda eski sürümü paketliyor; yeni sürüm yayınlanırken `tools/version.py` ile yeniden üretilmeli.
