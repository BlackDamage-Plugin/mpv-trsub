# mpv-trsub v1.2.0

## Türkçe

Tek tıkla dahili **otomatik altyazı eşitleme (LAPSE v2.6.0 + alass v2.0.0 / FFmpeg)** ve **anında geri alma (Undo)** eklendi — kullanıcı ayrı motor veya FFmpeg kurulumu yapmaz!

### Bu sürümdeki yenilikler

- **Alt çubukta 2 yeni düğme (`uosc.conf`):** `文A` Türkçe altyazı butonunun hemen sağında:
  - **Eşitle (`Alt+S`):** Aktif altyazıyı (harici veya gömülü `.srt`/`.ass`/`.ssa`/`.vtt`) seçili ses izine göre otomatik eşitler; sabit kayma, FPS drift ve parçalı/reklam arası kaymaları düzeltir.
  - **Geri Al (`Alt+Z`):** Eşitlenmiş parçayı kaldırır, orijinal altyazı izini ve önceki `sub-delay` değerini anında geri yükler.
- **Orijinal altyazı her zaman korunur:** Eşitlenmiş çıktı ayrı bir `.synced.<ext>` dosyasına yazılır; orijinal dosya ve video hiçbir zaman değiştirilmez.
- **Dahili motorlar (ek kurulum gerekmez):**
  - **LAPSE v2.6.0** (`lapse.exe` + `onnxruntime.dll` + `silero_vad.onnx`, GPL-3.0) — birincil motor (Silero neural VAD + güven kararı).
  - **alass v2.0.0** (`alass-cli.exe` + dahili `ffmpeg.exe`/`ffprobe.exe`, GPL-3.0) — ikincil/yedek motor ve gömülü altyazı çıkarma.
  - **ffsubsync** (MIT) — sistemde kuruluysa 3. yedek motor olarak otomatik algılanır.
  - Diğer değerlendirilen motorlar ve hariç tutulma gerekçeleri `SYNC_ENGINES.md` dosyasında, lisans metinleri `licenses/` ve `THIRD_PARTY_NOTICES.md` içinde yer alır.
- `v1.1.5` içindeki tüm yeni Türkçe altyazı sağlayıcıları (`altyazidb_api`, `thesubtitledb`, `subf2m`, `tvsubtitles`, `animekalesi`, `anizium`, `yifysubtitles`, `gestdown` vb.) dahildir.

### İndirilebilir dosyalar

- **`mpv-trsub-setup.exe`** — Windows x64 tam paket kurulum (trsub + uosc v5.13.0 + dahili LAPSE & alass/FFmpeg + tüm eklentiler).
- **`mpv-trsub.zip`** — Tüm dahili motorlar ve kaynak kodlar dâhil taşınabilir tam paket.

### Doğrulama ve bilinen sınırlamalar

- Gerçek `LAPSE v2.6.0` (Silero VAD) ve `alass v2.0.0` motorlarıyla gerçek sesli video + kaydırılmış `.srt` ve `.ass` örnekleri (sabit kayma, FPS drift, zaten senkron ve geri alma) canlı olarak test edilip doğrulandı.
- Python birim testleri, Lua harness, gerçek `libmpv-2.dll` + `uosc v5.13.0` canlı testi ve Windows CI NSIS EXE kurulum/kaldırma smoke testleri geçti.
- Gömülü görüntü tabanlı altyazılar (PGS/VobSub) otomatik metin eşitleme kapsamında değildir; Python 3.7+ sistemde kurulu olmalıdır.

---

## English

Added one-click built-in **automatic subtitle synchronization (LAPSE v2.6.0 + alass v2.0.0 / FFmpeg)** and **instant Undo** — no separate engine or FFmpeg setup required!

### What's new in v1.2.0

- **Two new bottom-bar buttons (`uosc.conf`)** right next to the `文A` subtitle button:
  - **Sync (`Alt+S`):** Automatically aligns the active subtitle (external or embedded `.srt`/`.ass`/`.ssa`/`.vtt`) to the selected audio track — handling constant offsets, FPS drift, and split/cut shifts.
  - **Undo (`Alt+Z`):** Removes the synced track, restores the original subtitle track and previous `sub-delay`, and cleans up the temporary `.synced.` file.
- **Original subtitle is always preserved:** Synced output is written to a separate `.synced.<ext>` file; the original subtitle and video file are never modified.
- **Bundled sync engines (zero extra setup on Windows x64):**
  - **LAPSE v2.6.0** (`lapse.exe` + `onnxruntime.dll` + `silero_vad.onnx`, GPL-3.0) — primary engine (Silero neural VAD + confidence verdicts).
  - **alass v2.0.0** (`alass-cli.exe` + bundled `ffmpeg.exe`/`ffprobe.exe`, GPL-3.0) — fallback engine and embedded subtitle extractor.
  - **ffsubsync** (MIT) — auto-detected as optional 3rd fallback if installed in PATH.
  - Full open-source engine evaluation is documented in `SYNC_ENGINES.md`; licenses are included in `licenses/` and `THIRD_PARTY_NOTICES.md`.
- Includes all `v1.1.5` Turkish subtitle providers (`altyazidb_api`, `thesubtitledb`, `subf2m`, `tvsubtitles`, `animekalesi`, `anizium`, `yifysubtitles`, `gestdown`, etc.).

### Downloads

- **`mpv-trsub-setup.exe`** — Full Windows x64 bundle installer (trsub + uosc v5.13.0 + bundled LAPSE & alass/FFmpeg + all companion scripts).
- **`mpv-trsub.zip`** — Full portable archive including bundled sync engines and source.

### Verification and known limitations

- Verified live with real `LAPSE v2.6.0` (Silero VAD) and `alass v2.0.0` binaries on real audio video + shifted `.srt` and `.ass` samples (constant shift, FPS drift, already-synced, and undo).
- Python unit tests, Lua harness, real `libmpv-2.dll` + `uosc v5.13.0` live test, and Windows CI NSIS EXE install/uninstall smoke tests passed.
- Embedded image subtitles (PGS/VobSub) are not supported for text sync; Python 3.7+ is still required on the host.
