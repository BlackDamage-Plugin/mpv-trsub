# mpv-trsub v1.1.0

## Türkçe

`mpv.net` için tek tıkla tam paket kurulum (`trsub` Türkçe altyazı eklentisi + `uosc v5.13.0` modern arayüz + oynatıcı özelleştirmeleri) ve **3 yeni altyazı sağlayıcısı**.

### Bu sürümdeki yenilikler

- **Anizium sağlayıcısı (`anizium`, yalnızca anime altyazı):** `api.anizium.co` üzerinden eşleşen anime bölümünün yalnızca Türkçe altyazı dosyasını (`.ass`/`.srt`/`.vtt`) indirir (video akışı/indirme yapmaz; WebVTT gelirse otomatik olarak standart `.srt` biçimine çevirir). `Ağ & API Ayarları` menüsünden veya `trsub.conf` içinden kişisel `anizium_session` (`user-session`) değeri girilerek etkinleştirilir.
- **YIFY Subtitles (`yifysubtitles`):** Filmler için 100% anahtarsız Türkçe altyazı kaynağı (`yifysubtitles.ch`).
- **Gestdown / Addic7ed (`gestdown`):** Diziler için 100% anahtarsız Türkçe altyazı JSON API kaynağı (`api.gestdown.info`).
- **Tam paket EXE kurulumu (`mpv-trsub-setup.exe`):** `scripts\trsub`, `scripts\uosc` (`v5.13.0`), `fonts\`, `script-opts\uosc.conf`, `mpv.conf`, `input.conf` ve tüm yardımcı eklentileri (`crop_stretch.lua`, `autoload.lua`, `quality-menu.lua`, `sponsorblock.lua`, `thumbfast.lua`) tek tıkla kurar; mevcut `trsub.conf` ayarlarını korur.

### İndirilebilir dosyalar

- **`mpv-trsub-setup.exe`** — Windows kullanıcı hesabına (`%APPDATA%\mpv.net`) tam kurulum yapar.
- **`mpv-trsub.zip`** — Elle kurulum veya `KURULUM.bat` ile kurulum için tam kaynak paket.

Kurulumdan sonra `mpv.net`'i kapatıp yeniden açın.

### Doğrulama ve bilinen sınırlamalar

- Python birim testleri (`anizium`, `yifysubtitles`, `gestdown`, `subsource`, ağ/DoH ve kurulum manifest testleri), Lua harness ve Windows CI NSIS EXE kurulum/kaldırma smoke testleri geçti.
- `yifysubtitles` ve `gestdown` canlı olarak doğrulandı.
- `anizium` arama/bölüm uçları canlı doğrulandı; `/anime/source` ucu kişisel `user-session` gerektirdiği için oturum olmadan temiz şekilde atlanır ve indirme akışı birim testleriyle doğrulandı.

---

## English

One-click full `mpv.net` bundle (`trsub` Turkish subtitle plugin + `uosc v5.13.0` UI + companion scripts/configs) with **3 new subtitle providers**.

### What's new in v1.1.0

- **Anizium provider (`anizium`, anime subtitles only):** Fetches only matching Turkish subtitle tracks (`.ass`/`.srt`/`.vtt`) from `api.anizium.co` (never streams or downloads video; automatically converts WebVTT to `.srt`). Requires a user-provided `anizium_session` (`user-session`) configured in `trsub.conf` or the in-player `Ağ & API Ayarları` menu.
- **YIFY Subtitles (`yifysubtitles`):** Keyless Turkish movie subtitles (`yifysubtitles.ch`).
- **Gestdown / Addic7ed (`gestdown`):** Keyless Turkish TV series subtitles (`api.gestdown.info`).
- **Full-bundle Windows EXE installer (`mpv-trsub-setup.exe`):** Installs `trsub`, `uosc v5.13.0`, `fonts\`, `uosc.conf`, `mpv.conf`, `input.conf`, and all companion Lua scripts in one click while preserving existing `trsub.conf`.

### Downloads

- **`mpv-trsub-setup.exe`** — Installs the full bundle into `%APPDATA%\mpv.net` for the current Windows user.
- **`mpv-trsub.zip`** — Full source archive for manual installation or running `KURULUM.bat`.

Restart `mpv.net` after installation.

### Verification and known limitations

- Python unit tests, Lua integration harness, PowerShell install/upgrade checks, and Windows CI NSIS EXE install/uninstall smoke tests passed.
- `yifysubtitles` and `gestdown` were verified live.
- `anizium` search/episode endpoints were verified live; `/anime/source` requires a user-provided `user-session` (skips cleanly when absent; subtitle extraction and VTT-to-SRT conversion verified by unit tests).
