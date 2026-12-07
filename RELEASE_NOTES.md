# mpv-trsub v1.1.3

## Türkçe

Anizium artık Cloudstream eklentisinde paketlenmiş `user-session` varsayılanıyla giriş istemeden denenir. Kullanıcı oturumu yalnız varsayılan reddedilirse isteğe bağlı olarak girilebilir. `v1.1.2` Anizium altyazı uyarlaması, `v1.1.1` mpv/mpv.net shim düzeltmesi ve YIFY Subtitles / Gestdown sağlayıcıları dahildir.

### Bu sürümde

- Anizium `user-session` varsayılanı sağlayıcıya eklendi; boş `anizium_session` artık sağlayıcıyı atlamaz.
- Varsayılan oturum 401 ile reddedilirse Anizium ayarından özel `user-session` girilebilir.
- Anizium yalnız HTTPS Türkçe altyazı bağlantılarını indirir, video akışına/indirmesine dokunmaz; `.vtt` → `.srt` dönüşümü ve `.ass` / `.ssa` desteği korunur.

### Doğrulama ve sınırlar

- Varsayılan oturumun tüm Anizium API çağrılarına eklendiği mock HTTP testleriyle doğrulanır.
- Python testleri, Lua harness ve Windows kurulum/kaldırma smoke testleri çalıştırılır.
- Anizium canlı API/indirme akışı bu sürüm çalışmasında doğrulanmış değildir; varsayılan oturumun geçerliliği servis tarafından değiştirilebilir.

### İndirilebilir dosyalar

- **`mpv-trsub-setup.exe`** — Tam Windows kurulumu.
- **`mpv-trsub.zip`** — Elle kurulum ve kaynak paketi.

---

## English

Anizium now tries the `user-session` fallback bundled in the Cloudstream plugin, without asking users to log in first. A personal session can optionally be entered if the fallback is rejected. Includes the `v1.1.2` Anizium subtitle adapter, the `v1.1.1` mpv/mpv.net shim fix, and YIFY Subtitles / Gestdown.

### What's new

- Added the upstream-bundled Anizium `user-session` fallback; an empty `anizium_session` no longer skips the provider.
- If the fallback receives HTTP 401, users can configure a personal `user-session` in Anizium settings.
- Anizium still downloads only HTTPS Turkish subtitle URLs, never video; `.vtt` → `.srt` conversion and `.ass` / `.ssa` support are retained.

### Verification and limitations

- Mock HTTP tests verify that the fallback session is attached to Anizium API calls.
- Python tests, Lua harness, and Windows install/uninstall smoke tests are run.
- Anizium's live API/download flow has not been verified in this release work; the service may rotate or reject its bundled default session.

### Downloads

- **`mpv-trsub-setup.exe`** — Full Windows installer.
- **`mpv-trsub.zip`** — Manual-install/source package.
