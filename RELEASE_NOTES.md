# mpv-trsub v1.0.1

## Türkçe

`mpv.net` için tek tıkla tam paket kurulum (`trsub` Türkçe altyazı eklentisi + `uosc v5.13.0` modern arayüz + oynatıcı özelleştirmeleri).

### Bu sürümdeki düzeltmeler ve yenilikler

- **Tam paket EXE kurulumu (`mpv-trsub-setup.exe`):** `v1.0.0` EXE'si yalnızca `scripts\trsub` dosyasını kuruyordu. `v1.0.1` ile kurulum EXE'si artık sıfır `mpv.net` üstüne **tüm paketi** tek tıkla kurar:
  - `trsub` Türkçe altyazı eklentisi (renkli, tıklanabilir `uosc` menüsü, hover ile tek tıkla altyazı silme, videosuz başlık arama)
  - `uosc v5.13.0` arayüzü, ikon fontları (`fonts\`) ve özel alt kontrol çubuğu (`script-opts\uosc.conf`: `文A` çeviri butonu, oynat/durdur, hız, kırp/uzat butonları)
  - Tüm yardımcı oynatıcı eklentileri: `crop_stretch.lua` (otomatik siyah bar kırpma & ekran uzatma), `autoload.lua`, `quality-menu.lua`, `sponsorblock.lua`, `thumbfast.lua`
  - `mpv.conf` ve `input.conf` (mevcut ayarlar varsa `.bak` olarak yedeklenir; mevcut `trsub.conf` korunur ve kaldırma sırasında silinmez)
- **Çok kelimeli başlık araması düzeltildi:** Gerçek `uosc v5.13.0` üzerinde `"Ballerina 2025"` gibi çok kelimeli başlık yazarken boşluk (`Space`) tuşunun arama kutusunu erken kapatması sorunu giderildi.

### İndirilebilir dosyalar

- **`mpv-trsub-setup.exe`** — Windows kullanıcı hesabına (`%APPDATA%\mpv.net`) tam kurulum yapar. Var olan `trsub.conf` dosyasını korur; mevcut `mpv.conf`, `input.conf` ve `uosc.conf` dosyalarını `.bak` olarak yedekler.
- **`mpv-trsub.zip`** — Elle kurulum veya `KURULUM.bat` ile kurulum için tam kaynak paket.

Kurulumdan sonra `mpv.net`'i kapatıp yeniden açın. Ayrıntılar için `README.md` ve `MPV_ENV.md` dosyalarına bakın.

### Doğrulama ve bilinen sınırlamalar

- Python birim testleri, Lua harness, PowerShell kurulum/yükseltme ve Windows CI NSIS EXE kurulum/kaldırma smoke testleri geçti.
- `trsub` arama ve hover silme akışları gerçek Windows `libmpv-2.dll` (`mpv v0.41`) + `uosc v5.13.0` üzerinde doğrulandı.
- SubSource sağlayıcısı deneyseldir (mock testleriyle doğrulandı; canlı servis erişimi ağ/API koşullarına bağlıdır).

---

## English

One-click full bundle release for `mpv.net` (`trsub` Turkish subtitle plugin + `uosc v5.13.0` modern UI + companion player scripts and configs).

### What's fixed & included in v1.0.1

- **Full-bundle Windows EXE installer (`mpv-trsub-setup.exe`):** `v1.0.0` only installed `scripts\trsub`. Starting with `v1.0.1`, the EXE installs the complete `mpv.net` setup onto a clean profile in one click:
  - `trsub` Turkish subtitle plugin (color-coded clickable `uosc` menu, hover one-click subtitle deletion, standalone title search without an open video)
  - `uosc v5.13.0` UI, icon fonts (`fonts\`), and custom bottom control bar (`script-opts\uosc.conf` with `文A` translate, play/pause, speed, and crop/stretch controls)
  - Companion Lua scripts: `crop_stretch.lua` (auto black-bar crop & stretch), `autoload.lua`, `quality-menu.lua`, `sponsorblock.lua`, `thumbfast.lua`
  - `mpv.conf` and `input.conf` (existing configs are backed up to `.bak`; existing `trsub.conf` is preserved on install and kept on uninstall)
- **Fixed multi-word title search:** Typing a space (`Space`) inside `uosc v5.13.0` search palettes no longer triggers an early submit before finishing multi-word titles (e.g., `"Ballerina 2025"`).

### Downloads

- **`mpv-trsub-setup.exe`** — Installs the full bundle into `%APPDATA%\mpv.net` for the current Windows user. Preserves existing `trsub.conf` and backs up existing `mpv.conf` / `input.conf` / `uosc.conf` to `.bak`.
- **`mpv-trsub.zip`** — Full source archive for manual installation or running `KURULUM.bat`.

Restart `mpv.net` after installation. See `README.md` and `MPV_ENV.md` for details.

### Verification and known limitations

- Python unit tests, Lua integration harness, PowerShell install/upgrade checks, and Windows CI NSIS EXE install/uninstall smoke tests passed.
- `trsub` search and hover-delete flows were verified against real Windows `libmpv-2.dll` (`mpv v0.41`) + `uosc v5.13.0`.
- The SubSource provider is experimental (validated with mock tests; live availability depends on network/API access).
