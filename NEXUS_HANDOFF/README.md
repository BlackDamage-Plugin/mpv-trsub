# NEXUS_HANDOFF — Devir Teslim Paketi (Yeni Oturum İçin)

> **Ne bu klasör?** NEXUS PRO (Altyazı Çeviri Paneli) projesini GitHub'a taşıma ve
> gerçek Windows EXE'ye dönüştürme çalışmasının tüm araştırmalarını, envanterini ve
> planlarını içeren devir paketi. Yeni oturum buradan doğrudan devam edebilir.

---

## 1. Durum özeti (2026-12-08 itibarıyla)

| Konu | Durum |
|---|---|
| Proje kaynak yeri | **Google Drive klasörü** (henüz GitHub'a YÜKLENMEDİ) |
| Drive kök klasör ID | `1ZmgRYPEeyQsqD-fDFR7GvYKtEtINsST1` |
| Drive bağlantısı | https://drive.google.com/drive/folders/1ZmgRYPEeyQsqD-fDFR7GvYKtEtINsST1?usp=sharing |
| Hedef GitHub reposu | **`BlackDamage-Plugin/nexus-panel`** (public, kullanıcı tarafından oluşturuldu — 2026-12-08) |
| GitHub auth | `gh` → **BlackDamage-Plugin** hesabı girişli (GH_TOKEN) |
| Araştırma | ✅ Tamamlandı (7 başlık — bkz. `ARAŞTIRMA_NOTLARI.md`) |
| Ana rehber | ✅ Hazır — `NEXUS_GITHUB_EXE_REHBERI.md` |
| Drive envanteri | ✅ Tam (kök 75 öğe + tüm alt klasörler, dosya ID'leriyle) — bkz. `DRIVE_ENVANTER.md` |
| Drive'dan indirme | ❌ YAPILMADI (sıradaki adım) |
| Kodun GitHub'a yüklenmesi | ❌ YAPILMADI |
| EXE derlemesi | ❌ YAPILMADI |

## 2. Dosyalar

| Dosya | İçerik |
|---|---|
| **`NEXUS_GITHUB_EXE_REHBERI.md`** | ANA REHBER: araştırma özeti, GitHub mimarisi, .gitignore, GitHub Actions YAML, PyInstaller spec taslağı, Inno Setup .iss, tuzak tablosu, DPAPI, yol haritası (Faz 0→4), kaynakça |
| **`DRIVE_ENVANTER.md`** | Drive klasörünün tam envanteri: her dosyanın ID'si, boyutu ve indirme/hariç/sır kararı — indirme sırasında doğrudan kullanılacak |
| **`ARAŞTIRMA_NOTLARI.md`** | 7 araştırma başlığının detaylı ham notları ve tüm kaynak linkleri |
| **`README.md`** | Bu dosya |

## 3. Yeni oturum için sıradaki adımlar (sırayla)

1. **Faz 0 — Drive'dan indirme:** `DRIVE_ENVANTER.md`'deki kararlara göre "İNDİR"
   işaretli dosyaları Drive connector'ı (`list_files`/`download_file`/`read_file_text`)
   ile `nexus-panel` repoya indir. Envanterde her dosyanın ID'si hazır — sıfırdan
   listelemeye gerek yok.
2. **Sırların temizlenmesi:** `api_keys.txt`, `tmdb_api_key.txt`, `exhausted_api_keys.txt`,
   `keys_status.json` → git'e girmez; `packaging/api_keys.example.txt` şablonu yazılır.
   **Kullanıcıya anahtar rotasyonu (yenileme) hatırlatılacak.**
3. **İskelet:** `.gitignore`, `README.md`, `LICENSE`, `packaging/nexus.spec`,
   `.github/workflows/build-windows.yml` (rehberdeki taslaklar kullanılacak).
4. **Commit + PR → merge.**
5. **Faz 1 — İlk EXE:** `ng_app.py` freeze uyumu (rehber Bölüm 2.2) + PyInstaller onedir
   + GitHub Actions ilk yeşil koşu.

## 4. KRİTİK UYARILAR (yeni oturum bunları atlarsa hata olur)

1. 🔴 **`api_keys.txt` (≈7 KB GERÇEK API ANAHTARI içeriyor!)** — hiçbir şekilde git'e
   girmez. Drive bağlantısı paylaşıma açık olduğundan kullanıcıya **anahtarları iptal/
   yenile** hatırlatması yapılacak.
2. 🔴 **Frozen EXE'de `subprocess [sys.executable, "x.py"]` ÇALIŞMAZ** —
   `ng_app.py` → `manual_translator.py` / `ass_qa_checker.py` / `fandom_glossary.py`
   çağrıları rehber Bölüm 2.4'teki 3 çözümle dönüştürülmeli (en kritik teknik madde).
3. 🔴 **`freeze_support()` main guard'ın ilk satırı** — yoksa sonsuz süreç döngüsü.
4. 🟡 Büyük dosyalar: `phrases.json` 26 MB, `glossary/series_glossary.json` **6 MB**,
   `tr_wordset_clean.pkl` 8.2 MB, `romaji_kanwa_set.pkl` 8.6 MB → rehber Bölüm 1.3'e
   göre karar (Faz 1'de normal commit; dump'lar asla).
5. 🟡 `offline_*` büyük dump'ları (~770 MB) zaten Drive'da bilinçli olarak yok — indirme
   listesinde de yok.
6. 🟡 Repo yapısı: kod `nexus-panel` repo KÖKÜNE (mpv-trsub'daki `nexus/` önerisi
   geçersiz — artık ayrı repo var, doğrudan köke).
7. 🟢 Referans CI: `BlackDamage-Plugin/mpv-trsub/.github/workflows/build-installer.yml`
   (NSIS + workflow_dispatch + release) — aynı konvansiyonlar kullanılacak.

## 5. Proje künyesi (proje ne?)

**NEXUS PRO — AI Subtitle Engine v3.0**: Anime/dizi/film altyazılarını (.ass/.srt/.vtt +
video içi akış) OpenRouter/Gemini/DeepSeek/Claude/OpenAI uyumlu API'lerle Türkçe'ye çeviren
masaüstü panel.

- **UI:** NiceGUI + FastAPI + pywebview (native pencere) — `Sadece Çeviri/ng_app.py`
- **Çalıştırma:** `BASLAT_PANEL.bat` (konsollu) / `BASLAT_PANEL_GIZLI.vbs` (gizli)
- **Pipeline:** medya tespiti → sözlük/bağlam → ASS ön işleme (etiket koruma, karaoke,
  şarkı sözü) → dil/romaji eleme → batch AI çeviri + anahtar rotasyonu → QA/CPS doğrulama →
  HTML rapor
- **Paketler:** `processor/` (+`pipeline/main.py` 209 KB), `translator_pkg/`
  (`subtitle_translator.py` 121 KB, `key_manager.py`), `glossary/`, `termbase/`,
  `ass_reader/`, `tag_library/`, `detector/`, `romaji/`, `media_id/`, `offline_db/`,
  `utils_pkg/`, `_vendor/` (pysubs2, pyonfx, ass_tag_parser)
- **Bağımlılıklar:** `requirements_full.txt` (nicegui, pywebview, pysubs2, lingua,
  fugashi, pykakasi, tenacity, pybreaker, diskcache, wordfreq, rapidfuzz...)
- **Önceki deneme:** `Sadece Çeviri/build_manual.spec` mevcut (eski PyInstaller denemesi —
  başlangıç noktası olabilir ama doğrulanmamış)
