# mpv-trsub v1.0.0

## Türkçe

mpv.net için Türkçe altyazı arama ve indirme eklentisinin ilk yayın sürümü.

### İndirilebilir dosyalar

- **`mpv-trsub-setup.exe`** — Windows kullanıcı hesabına kurulum yapar. Var olan `trsub.conf` ayar dosyasını korur; kaldırma sırasında kullanıcı ayarlarını silmez.
- **`mpv-trsub.zip`** — Elle kurulum veya inceleme için kaynak paket.

Kurulumdan sonra mpv.net'i yeniden başlatın. Ayrıntılı adımlar için depodaki `README.md` dosyasına bakın.

### Doğrulama ve bilinen sınırlamalar

Yayın dosyaları Windows CI'da derlendi; Python/Lua testleri, PowerShell kurulum-yükseltme kontrolleri ve EXE kurulum/kaldırma smoke testleri başarılı oldu. Gerçek mpv.net GUI'sinde elle test yapılmadı. SubSource sağlayıcısı deneysel durumda ve yalnızca mock testleriyle doğrulandı; canlı servis doğrulaması yapılmadı.

## English

The first release of the Turkish subtitle search and download plugin for mpv.net.

### Downloads

- **`mpv-trsub-setup.exe`** — Installs for the current Windows user. Preserves an existing `trsub.conf` and leaves user settings intact when uninstalled.
- **`mpv-trsub.zip`** — Source package for manual installation or inspection.

Restart mpv.net after installation. See the repository's `README.md` for detailed setup instructions.

### Verification and known limitations

The release files were built on Windows CI. Python/Lua tests, PowerShell install/upgrade checks, and EXE install/uninstall smoke tests passed. The plugin was not manually tested in the mpv.net GUI. The SubSource provider is experimental and has only been validated with mock tests; it has not been verified against the live service.
