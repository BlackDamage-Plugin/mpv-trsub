# mpv-trsub v1.1.2

## Türkçe

Anizium anime altyazı entegrasyonu, kaynak Cloudstream eklentisinin istek akışına göre tamamlandı. `v1.1.1` mpv/mpv.net shim düzeltmesi ve `v1.1.0` YIFY Subtitles / Gestdown sağlayıcıları da dahildir.

### Bu sürümde

- **Anizium (`anizium`)**: Cloudstream eklentisinin arama, anime ayrıntısı ve `/anime/source` akışı incelenerek uyarlama yapıldı. Bölüm planı ve 1/2/4 kaynak sunucuları kullanılır.
- Anizium `user-session` değeri ayarlar menüsünden girilebilir; eksik oturum sağlayıcıyı atlar, 401 ise yenileme yönlendirmesi verir.
- Yalnız HTTPS Türkçe altyazı bağlantıları indirilir. Video akışı/indirmesi yapılmaz. `.srt`, `.ass` ve `.ssa` korunur; `.vtt`, `.srt` biçimine çevrilir.
- Belirsiz başlık aramalarında rastgele ilk bölüm seçilmez.
- **YIFY Subtitles** ve **Gestdown / Addic7ed** sağlayıcıları ile `v1.1.1` kurulum shim temizliği korunmuştur.

### Doğrulama ve sınırlar

- Anizium için mock HTTP birim testleri; mevcut Python testleri ve Lua harness çalıştırılır.
- Anizium canlı API/indirme akışı bu sürüm çalışmasında doğrulanmış değildir.

### İndirilebilir dosyalar

- **`mpv-trsub-setup.exe`** — Tam Windows kurulumu.
- **`mpv-trsub.zip`** — Elle kurulum ve kaynak paketi.

---

## English

Completes the Anizium anime subtitle integration against the request flow found in the source Cloudstream plugin. Includes the `v1.1.1` mpv/mpv.net shim fix and the YIFY Subtitles / Gestdown providers from `v1.1.0`.

### What's new

- **Anizium (`anizium`)**: Adapter follows the plugin's search, anime-details, and `/anime/source` flow, including its episode plan and source server IDs 1/2/4.
- Configure the Anizium `user-session` in the settings menu. A missing session cleanly skips the provider; HTTP 401 requests a refreshed session.
- Downloads only HTTPS Turkish subtitle URLs; it never streams or downloads video. `.srt`, `.ass`, and `.ssa` are preserved; `.vtt` is converted to `.srt`.
- Ambiguous title-only searches do not silently select the first episode.
- Retains **YIFY Subtitles**, **Gestdown / Addic7ed**, and the `v1.1.1` installer cleanup for old loader shims.

### Verification and limitations

- Anizium mock HTTP unit tests, the existing Python suite, and Lua harness are run for this release.
- Anizium's live API/download flow has not been verified in this release work.

### Downloads

- **`mpv-trsub-setup.exe`** — Full Windows installer.
- **`mpv-trsub.zip`** — Manual-install/source package.
