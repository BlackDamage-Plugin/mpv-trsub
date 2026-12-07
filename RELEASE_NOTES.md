# mpv-trsub v1.1.1

## Türkçe

Kritik sıcak düzeltme (hotfix): `文A` altyazı butonunun / `Ctrl+T` kısayolunun gerçek `mpv.net` üzerinde açılmaması sorunu giderildi.

### Bu sürümdeki düzeltme

- **`scripts/trsub.lua` ve `scripts/uosc.lua` çakışması kaldırıldı:** Gerçek `mpv` / `mpv.net` klasör tabanlı eklentileri (`scripts/trsub/main.lua` ve `scripts/uosc/main.lua`) doğrudan otomatik yükler. Önceki sürümlerde eklenen tek dosyalı `scripts/trsub.lua` shim dosyası gerçek `mpv`'de `mp.get_script_directory() == nil` yüzünden fatal Lua hatası verip `trsub/menu` bağını kilitliyordu.
- **Otomatik temizlik:** `v1.1.1` kurulum EXE'si ve `install-windows.ps1` eski sürümlerden kalan `scripts/trsub.lua` / `scripts/uosc.lua` dosyalarını otomatik siler.
- `v1.1.0` içindeki tüm özellikler (`anizium` anime altyazı sağlayıcısı, anahtarsız `yifysubtitles` ve `gestdown`, `uosc v5.13.0` tam paket kurulumu) aynen dahildir.

### İndirilebilir dosyalar

- **`mpv-trsub-setup.exe`** — Windows kullanıcı hesabına (`%APPDATA%\mpv.net`) tam kurulum yapar ve eski `trsub.lua` çakışmasını temizler.
- **`mpv-trsub.zip`** — Elle kurulum veya `KURULUM.bat` için tam kaynak paket.

---

## English

Critical hotfix resolving the issue where clicking the `文A` subtitle button or pressing `Ctrl+T` failed to open the menu in real `mpv.net`.

### What's fixed

- **Removed broken `scripts/trsub.lua` and `scripts/uosc.lua` loader shims:** Real `mpv` / `mpv.net` natively auto-loads `scripts/<dir>/main.lua`. Single-file loader shims calling `mp.get_script_directory()` return `nil` in real `mpv`, causing a fatal Lua error that hijacked the `trsub` script name and broke `script-binding trsub/menu`.
- **Automatic cleanup:** Both the `v1.1.1` EXE installer and `install-windows.ps1` automatically delete any stale `scripts/trsub.lua` / `scripts/uosc.lua` from earlier installs.
- Includes all `v1.1.0` features (`anizium` subtitle-only anime provider, keyless `yifysubtitles` and `gestdown`, full `uosc v5.13.0` bundle).

### Downloads

- **`mpv-trsub-setup.exe`** — Installs the full bundle into `%APPDATA%\mpv.net` and cleans up stale shims.
- **`mpv-trsub.zip`** — Full source archive for manual installation or running `KURULUM.bat`.
