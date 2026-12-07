#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
trsub backend — mpv / mpv.net için otomatik Türkçe altyazı arama & indirme.

Kullanım:
  mpv modunda (Lua çağırır):  python trsub.py            ← istek JSON'u stdin'den gelir
  komut satırı (test):        python trsub.py search "Ballerina.2025.1080p.BluRay.x264-YTS.mkv"
                              python trsub.py search "Dizi.S01E05.mkv" --providers turkcealtyazi,subdl
                              python trsub.py search "..." --get 1 --dest .     ← 1. sonucu indir
                              python trsub.py parse  "dosya adı"
                              python trsub.py selftest                          ← ortam + site erişim testi

Sadece standart kütüphane kullanılır; pip gerekmez. Python 3.7+.
"""
import json
import os
import re
import sys
import tempfile
import time
import traceback
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import core  # noqa: E402
from core import (Http, ProviderError, SkipProvider, parse_media, score_item, extract_archive,  # noqa: E402
                  pick_subtitle_files, write_subtitle, decode_subtitle, dir_writable, ensure_dir,
                  safe_name, episode_in_name, log, archive_tools, sniff, SUB_EXTS,
                  _find_tool, _run_quiet, find_ffmpeg, find_ffprobe)
import providers  # noqa: E402

VERSION = "1.2.7"

# Windows'ta stdout'u UTF-8'e zorla (Lua tarafı UTF-8 bekler)
for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass


# --------------------------------------------------------------------------
# Komutlar
# --------------------------------------------------------------------------
def cmd_search(req):
    cfg = dict(req.get("config") or {})
    cfg["_cache_dir"] = req.get("cache_dir") or ""
    pname = (req.get("provider") or "").strip().lower()
    t0 = time.time()
    try:
        prov = providers.get(pname)
    except KeyError:
        return {"ok": False, "provider": pname, "label": pname, "status": "error",
                "error": "bilinmeyen sağlayıcı: %s" % pname, "results": []}
    q = parse_media(req.get("media") or {})
    out = {"ok": True, "provider": pname, "label": prov.LABEL, "status": "ok", "error": "",
           "query": q.to_dict(), "display": q.display, "results": []}
    http = Http(cfg)
    try:
        items = prov.search(http, q, cfg) or []
    except SkipProvider as e:
        out.update(status="skipped", note=str(e))
        items = []
    except ProviderError as e:
        out.update(status="error", error=str(e))
        items = []
    except Exception as e:  # beklenmeyen → yine de düzgün JSON dön
        log("".join(traceback.format_exception(type(e), e, e.__traceback__)))
        out.update(status="error", error="%s: %s" % (type(e).__name__, str(e)[:160]))
        items = []

    allow_mt = str(cfg.get("machine_translations", "yes")).lower() not in ("no", "false", "0")
    res = []
    for it in items:
        it.setdefault("provider", pname)
        it.setdefault("label", prov.LABEL)
        it["label"] = prov.LABEL
        if it.get("machine") and not allow_mt:
            continue
        it["score"] = score_item(it, q)
        res.append(it)
    res.sort(key=lambda x: x.get("score", 0), reverse=True)
    try:
        limit = int(cfg.get("max_results_per_provider") or 15)
    except Exception:
        limit = 15
    out["results"] = res[:limit] if limit > 0 else res
    out["total"] = len(res)
    out["elapsed"] = round(time.time() - t0, 2)
    return out


def _dest_for(req, q, cfg):
    media = req.get("media") or {}
    cache_dir = req.get("cache_dir") or ""
    save_next = str(cfg.get("save_next_to_video", "yes")).lower() not in ("no", "false", "0")
    base = os.path.splitext(q.filename)[0] if (q.filename and not q.is_url) else safe_name(media.get("title") or q.title or "altyazi")
    if not q.is_url and save_next and q.dirname and dir_writable(q.dirname):
        return q.dirname, base
    d = os.path.join(cache_dir, "subs") if cache_dir else os.path.join(os.path.expanduser("~"), "trsub_subs")
    ensure_dir(d)
    return d, safe_name(base)


def cmd_download(req):
    cfg = dict(req.get("config") or {})
    cache_dir = req.get("cache_dir") or ""
    cfg["_cache_dir"] = cache_dir
    item = req.get("item") or {}
    pname = (item.get("provider") or req.get("provider") or "").strip().lower()
    try:
        prov = providers.get(pname)
    except KeyError:
        return {"ok": False, "error": "bilinmeyen sağlayıcı: %s" % pname}
    q = parse_media(req.get("media") or {})
    http = Http(cfg)
    t0 = time.time()
    try:
        data, fname = prov.download(http, item, cfg)
        kind = sniff(data, fname)
        files = extract_archive(data, fname)
        subs = pick_subtitle_files(files, q)
        if not subs:
            names = ", ".join(n for n, _ in files[:6])
            raise ProviderError("arşivde altyazı dosyası yok (%s)" % (names or kind))
        dest_dir, base = _dest_for(req, q, cfg)
        name, content = subs[0]
        ext = os.path.splitext(name)[1].lower()
        tag = item.get("label") or pname
        path, created = write_subtitle(content, dest_dir, base, tag=tag, ext=ext)
        out = {"ok": True, "path": path, "created": created, "picked": name, "kind": kind,
               "dest_dir": dest_dir, "files": len(files), "elapsed": round(time.time() - t0, 2)}
        # Paket önbelleği: birden çok bölüm varsa hepsini sakla
        cached = 0
        if cache_dir and len(subs) > 1:
            eps = [episode_in_name(n, allow_bare=True)[1] for n, _ in subs]
            if sum(1 for e in eps if e is not None) >= 2:
                pid = safe_name("%s_%s" % (pname, str(item.get("id") or fname)), 60)
                pdir = os.path.join(cache_dir, "packs", pid)
                if ensure_dir(pdir):
                    for n, c in subs:
                        try:
                            with open(os.path.join(pdir, safe_name(n, 120)), "w", encoding="utf-8-sig", newline="\n") as f:
                                f.write(decode_subtitle(c).replace("\r\n", "\n"))
                            cached += 1
                        except Exception as e:
                            log("önbelleğe yazılamadı:", n, e)
                    try:
                        with open(os.path.join(pdir, "meta.json"), "w", encoding="utf-8") as f:
                            json.dump({"title": item.get("title") or q.title, "season": item.get("season") if item.get("season") is not None else q.season,
                                       "provider": pname, "provider_label": prov.LABEL,
                                       "source_release": item.get("release") or fname, "ts": time.time()}, f, ensure_ascii=False)
                    except Exception:
                        pass
        out["pack_cached"] = cached
        return out
    except ProviderError as e:
        return {"ok": False, "error": str(e), "elapsed": round(time.time() - t0, 2)}
    except Exception as e:
        log("".join(traceback.format_exception(type(e), e, e.__traceback__)))
        return {"ok": False, "error": "%s: %s" % (type(e).__name__, str(e)[:200])}


def cmd_parse(req):
    q = parse_media(req.get("media") or {})
    return {"ok": True, "query": q.to_dict(), "display": q.display}


def cmd_providers(req):
    return {"ok": True, "providers": providers.ALL, "labels": providers.labels(), "version": VERSION}


def cmd_set_option(req):
    """Persist an interactive setup value without rewriting unrelated mpv options."""
    allowed = {"subdl_api_key", "subsource_api_key", "altyazidb_api_key",
               "opensubtitles_api_key", "opensubtitles_username",
               "opensubtitles_password", "anizium_session", "anizium_profile", "proxy", "dns_over_https"}
    name = str(req.get("option") or "")
    value = str(req.get("value") or "")
    path = os.path.abspath(str(req.get("config_path") or ""))
    if name not in allowed:
        return {"ok": False, "error": "bu ayar etkileşimli olarak değiştirilemez"}
    if "\n" in value or "\r" in value:
        return {"ok": False, "error": "değer tek satır olmalı"}
    if os.path.basename(path).lower() != "trsub.conf" or os.path.basename(os.path.dirname(path)).lower() != "script-opts":
        return {"ok": False, "error": "mpv script-opts/trsub.conf yolu geçersiz"}
    if name == "dns_over_https" and value.lower() not in ("cloudflare", "google", "off"):
        return {"ok": False, "error": "DNS seçeneği cloudflare, google veya off olmalı"}
    if name == "proxy" and value and not value.lower().startswith(("http://", "https://")):
        return {"ok": False, "error": "proxy adresi http:// veya https:// ile başlamalı"}

    temp = None
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        try:
            with open(path, "r", encoding="utf-8") as f:
                lines = f.read().splitlines()
        except FileNotFoundError:
            lines = []
        pattern = re.compile(r"^\s*#?\s*" + re.escape(name) + r"\s*=")
        output = []
        replaced = False
        for line in lines:
            if pattern.match(line):
                if not replaced:
                    output.append(name + "=" + value)
                    replaced = True
            else:
                output.append(line)
        if not replaced:
            if output and output[-1] != "":
                output.append("")
            output.append(name + "=" + value)
        fd, temp = tempfile.mkstemp(prefix=".trsub-", suffix=".tmp", dir=os.path.dirname(path))
        try:
            os.chmod(temp, 0o600)
        except OSError:
            pass
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as f:
            f.write("\n".join(output) + "\n")
        os.replace(temp, path)
        return {"ok": True, "option": name, "path": path}
    except Exception as e:
        try:
            if temp and os.path.exists(temp):
                os.remove(temp)
        except OSError:
            pass
        return {"ok": False, "error": "ayar dosyasına yazılamadı: %s" % str(e)[:160]}


def cmd_sync(req):
    import sync as sync_mod
    cfg = req.get("config") or {}
    return sync_mod.sync_subtitle(
        video_path=req.get("video_path") or "",
        sub_path=req.get("sub_path") or "",
        cfg=cfg,
        audio_track=req.get("audio_track"),
        sub_external=bool(req.get("sub_external", True)),
        sub_ff_index=req.get("sub_ff_index"),
        sub_codec=req.get("sub_codec") or "",
        cache_dir=req.get("cache_dir") or "",
    )


def handle(req):
    cmd = (req.get("cmd") or "").lower()
    fn = HANDLERS.get(cmd)
    if not fn:
        return {"ok": False, "error": "bilinmeyen komut: %s" % cmd}
    return fn(req)


def cmd_restore_backup(req):
    """Resync ile oluşan .bak dosyasını geri yükler (kaydırmayı geri al)."""
    path = os.path.abspath(str(req.get("path") or ""))
    bak = path + ".bak"
    try:
        if not os.path.isfile(path) or not os.path.isfile(bak):
            return {"ok": False, "error": "yedek dosya yok (.bak)"}
        with open(bak, "rb") as f:
            data = f.read()
        with open(path, "wb") as f:
            f.write(data)
        return {"ok": True, "path": path, "restored_from": bak}
    except Exception as e:
        return {"ok": False, "error": "%s: %s" % (type(e).__name__, str(e)[:160])}


def cmd_set_machine(req):
    """Altyazıdosyasındaki mevcut Türkçe altyazıları listeler; 'makine çevirisi' işaretlileri döndürür.

    Bu komut ağ kullanmaz: diskteki .srt/.ass dosyalarını açar ve sözlük taramasıyla
    ("çeviri kokusu" — aşırı düzenli cümleler, İngilizce kalıntı) kabaca puanlar.
    Amaç yanlış altyazıyı silmek değil, kullanıcıya bilgi vermek.
    """
    path = os.path.abspath(str(req.get("path") or ""))
    if not path or not os.path.isfile(path):
        return {"ok": False, "error": "dosya bulunamadı"}
    try:
        with open(path, "rb") as f:
            text = decode_subtitle(f.read())
    except Exception as e:
        return {"ok": False, "error": str(e)[:160]}
    body = re.sub(r"<[^>]+>", "", text)
    words = re.findall(r"[A-Za-zÇĞİÖŞÜçğıöşü]+", body)
    if not words:
        return {"ok": True, "words": 0, "tur": 0.0}
    tur_chars = len(re.findall(r"[çğıöşüÇĞİÖŞÜ]", body))
    tur_stop = len(re.findall(r"(?i)\b(ve|bir|bu|da|de|için|ama|çok|daha|ne|ki|olan|olarak)\b", body))
    english = len(re.findall(r"(?i)\b(the|and|you|that|this|with|have|what|your|from)\b", body))
    return {"ok": True, "words": len(words), "tur_chars": tur_chars,
            "tur_stop": tur_stop, "english": english,
            "verdict": "muhtemelen Türkçe" if (tur_chars > 0 or tur_stop > 2) else "Türkçe olmayabilir"}


def _srt_time(sec, sep=","):
    ms = int(round(max(0.0, sec) * 1000))
    h, ms = divmod(ms, 3600000)
    m, ms = divmod(ms, 60000)
    s_, ms = divmod(ms, 1000)
    return "%02d:%02d:%02d%s%03d" % (h, m, s_, sep, ms)


# Sıra numarası ve girinti korunur; yalnız zaman damgaları değişir.
_SRT_CUE = re.compile(
    r"^([ \t]*)(\d+[ \t]*\n[ \t]*)?"
    r"(\d{1,2}:\d{2}:\d{2}[,.]\d{1,3})[ \t]*-->[ \t]*"
    r"(\d{1,2}:\d{2}:\d{2}[,.]\d{1,3})",
    re.M)


def _sub_to_seconds(ts):
    h, m, rest = ts.split(":")
    s_, _, ms = rest.replace(",", ".").partition(".")
    return int(h) * 3600 + int(m) * 60 + float(s_ + ("." + ms if ms else ""))


def cmd_resync(req):
    """Altyazı dosyasındaki tüm zaman damgalarını delta kadar kaydırır.

    delta > 0 → altyazı geç geliyor (ileri al)   delta < 0 → erken geliyor (geri al)
    Desteğe göre kaynak: SRT/VTT yeniden yazılır, ASS/SSA yalnız 'Dialogue:' satırları.
    Orijinal her zaman .bak olarak korunur.
    """
    path = os.path.abspath(str(req.get("path") or ""))
    try:
        delta = float(req.get("delta") or 0)
    except Exception:
        return {"ok": False, "error": "geçersiz kaydırma değeri"}
    if not path or not os.path.isfile(path):
        return {"ok": False, "error": "altyazı dosyası bulunamadı"}
    ext = os.path.splitext(path)[1].lower()
    if ext not in SUB_EXTS:
        return {"ok": False, "error": "desteklenmeyen altyazı türü: %s" % ext}
    try:
        with open(path, "rb") as f:
            raw = f.read()
        text = decode_subtitle(raw)
        shifted = 0

        def _clamp(t):
            return max(0.0, t + delta)

        text = text.replace("\r\n", "\n").replace("\r", "\n")
        if ext in (".srt", ".vtt", ".sub"):
            def repl(m):
                try:
                    a = _clamp(_sub_to_seconds(m.group(3)))
                    b = _clamp(_sub_to_seconds(m.group(4)))
                except Exception:
                    return m.group(0)
                return "%s%s%s --> %s" % (m.group(1), m.group(2) or "",
                                          _srt_time(a), _srt_time(b))

            if ext == ".vtt":
                _orig = repl
                def repl(m, _o=_orig):  # WebVTT: virgül değil nokta
                    return _o(m).replace(",", ".")
            new_text, shifted = _SRT_CUE.subn(repl, text)
        else:  # .ass / .ssa
            out_lines = []
            for line in text.splitlines():
                m = re.match(r"^(Dialogue:\s*[^,]*,)(\s*)(\d+):(\d{2}):(\d{2})\.(\d{1,2})(,)(\d+):(\d{2}):(\d{2})\.(\d{1,2})(.*)$",
                             line)
                if not m:
                    out_lines.append(line)
                    continue
                def fmt(h, mi, se, cs):
                    total = _clamp(int(h) * 3600 + int(mi) * 60 + int(se) + int(cs) / 100.0)
                    hh = int(total // 3600)
                    mm = int((total % 3600) // 60)
                    ss = int(total % 60)
                    cc = int(round((total - int(total)) * 100))
                    if cc >= 100:
                        cc = 99
                    return "%d:%02d:%02d.%02d" % (hh, mm, ss, cc)
                try:
                    a = fmt(m.group(3), m.group(4), m.group(5), m.group(6))
                    b = fmt(m.group(8), m.group(9), m.group(10), m.group(11))
                except Exception:
                    out_lines.append(line)
                    continue
                out_lines.append("%s%s,%s%s" % (m.group(1), a, b, m.group(12)))
                shifted += 1
            new_text = "\n".join(out_lines) + ("\n" if text.endswith("\n") else "")

        if not shifted:
            return {"ok": False, "error": "dosyada zaman damgası bulunamadı (bozuk altyazı?)"}
        bak = path + ".bak"
        if not os.path.exists(bak):
            with open(bak, "wb") as f:
                f.write(raw)
        with open(path, "w", encoding="utf-8-sig", newline="\n") as f:
            f.write(new_text.replace("\r\n", "\n"))
        return {"ok": True, "path": path, "backup": bak, "shifted": shifted, "delta": delta}
    except Exception as e:
        log("".join(traceback.format_exception(type(e), e, e.__traceback__)))
        return {"ok": False, "error": "%s: %s" % (type(e).__name__, str(e)[:160])}


def cmd_probe_subs(req):
    """Video dosyasındaki gömülü altyazı izlerini listeler (ffprobe)."""
    path = str(req.get("path") or "")
    cfg = dict(req.get("config") or {})
    ffprobe = find_ffprobe(cfg)
    if not path or not os.path.isfile(path) or not ffprobe:
        return {"ok": True, "tracks": [], "ffmpeg": bool(find_ffmpeg(cfg)),
                "note": "ffprobe yok" if not ffprobe else "dosya yok"}
    try:
        p = _run_quiet([ffprobe, "-v", "quiet", "-print_format", "json", "-show_streams",
                        "-select_streams", "s", path], timeout=30)
        data = json.loads(p.stdout or b"{}")
    except Exception as e:
        return {"ok": False, "tracks": [], "error": str(e)[:160], "ffmpeg": bool(find_ffmpeg(cfg))}
    tracks = []
    for st in data.get("streams") or []:
        tags = st.get("tags") or {}
        lang = (tags.get("language") or "").lower()
        tracks.append({
            "index": st.get("index"),
            "codec": st.get("codec_name") or "",
            "lang": lang,
            "title": tags.get("title") or tags.get("handler_name") or "",
            "tr": lang in ("tur", "tr", "turkish") or "türk" in (tags.get("title") or "").lower(),
        })
    return {"ok": True, "tracks": tracks, "ffmpeg": bool(find_ffmpeg(cfg))}


def cmd_extract_subs(req):
    """Gömülü Türkçe altyazıyı .srt olarak dışa aktarır (ffmpeg, ağ gerekmez)."""
    path = os.path.abspath(str(req.get("path") or ""))
    if not path or not os.path.isfile(path):
        return {"ok": False, "error": "video dosyası bulunamadı"}
    cfg = dict(req.get("config") or {})
    ffmpeg = find_ffmpeg(cfg)
    if not ffmpeg:
        return {"ok": False, "error": "ffmpeg bulunamadı — PATH'e ekle veya trsub.conf: ffmpeg_path="}
    stream_index = req.get("stream_index")
    dest_dir, _base = _dest_for(req, parse_media(req.get("media") or {}), dict(req.get("config") or {}))
    tmpdir = tempfile.mkdtemp(prefix="trsub-sub-", suffix="")
    try:
        out = os.path.join(tmpdir, "track.srt")
        args = [ffmpeg, "-v", "error", "-y", "-i", path]
        if stream_index is not None:
            args += ["-map", "0:%s" % stream_index]
        else:
            args += ["-map", "0:s:m:language:tur"]
        args += ["-c:s", "srt", out]
        p = _run_quiet(args, timeout=180)
        if not os.path.isfile(out) or os.path.getsize(out) == 0:
            err = decode_subtitle(p.stderr or b"")[:200] or "ffmpeg çıktı üretmedi"
            if "matches no streams" in err or "does not match" in err:
                err = "videoda Türkçe gömülü altyazı izi yok"
            return {"ok": False, "error": err.strip()}
        with open(out, "rb") as f:
            data = f.read()
        base = os.path.splitext(os.path.basename(path))[0]
        target, created = write_subtitle(data, dest_dir, safe_name(base), tag="gomulu", ext=".srt")
        return {"ok": True, "path": target, "created": created, "dest_dir": dest_dir,
                "dest": _srt_destination(target)}
    except Exception as e:
        log("".join(traceback.format_exception(type(e), e, e.__traceback__)))
        return {"ok": False, "error": "%s: %s" % (type(e).__name__, str(e)[:180])}
    finally:
        try:
            import shutil as _sh
            _sh.rmtree(tmpdir, ignore_errors=True)
        except Exception:
            pass


def _srt_destination(path):
    """Dosyanın klasörü — 'klasörü aç' için (MPV_ENV notlarıyla uyumlu)."""
    try:
        return os.path.dirname(os.path.abspath(path))
    except Exception:
        return ""


# --------------------------------------------------------------------------
# Komut satırı modu
# --------------------------------------------------------------------------
def _load_conf(path=None):
    cands = [path] if path else []
    cands += [
        os.path.join(HERE, "..", "..", "..", "script-opts", "trsub.conf"),
        os.path.join(os.environ.get("APPDATA", ""), "mpv.net", "script-opts", "trsub.conf"),
        os.path.join(os.environ.get("APPDATA", ""), "mpv", "script-opts", "trsub.conf"),
        os.path.expanduser("~/.config/mpv/script-opts/trsub.conf"),
    ]
    cfg = {}
    for c in cands:
        if c and os.path.isfile(c):
            with open(c, "r", encoding="utf-8-sig", errors="replace") as f:
                for line in f:
                    line = line.strip()
                    if not line or line.startswith("#") or "=" not in line:
                        continue
                    k, v = line.split("=", 1)
                    cfg[k.strip()] = v.strip()
            cfg["_conf_path"] = c
            break
    return cfg


def _default_cache_dir():
    if os.environ.get("APPDATA"):
        return os.path.join(os.environ["APPDATA"], "mpv.net", "trsub_cache")
    return os.path.expanduser("~/.config/mpv/trsub_cache")


def cmd_diagnose(req):
    """Sistem kontrolü: eşitleme motorları, FFmpeg, disk, Python, biçimler.

    Hiçbir şeyi değiştirmez, ağ kullanmaz. Kullanıcı "neden eşitleme
    çalışmıyor?" sorusunun cevabını tek ekranda görsün diye var.
    """
    import platform
    import shutil as _shutil

    out = {"ok": True, "checks": [], "summary": ""}
    checks = out["checks"]

    def add(name, state, detail, hint=""):
        # state: "ok" | "warn" | "fail"
        checks.append({"name": name, "state": state, "detail": detail, "hint": hint})

    # --- Python ---
    py = sys.version.split()[0]
    add("Python", "ok" if sys.version_info >= (3, 8) else "fail",
        "sürüm " + py, "" if sys.version_info >= (3, 8) else "Python 3.8+ gerekli")

    # --- platform ---
    add("Platform", "ok", platform.system() + " " + platform.release(), "")

    # --- eşitleme motorları ---
    try:
        import sync as sync_mod
        cfg = req.get("config") or {}
        eng = sync_mod.locate_engines(cfg)
    except Exception as exc:  # noqa: BLE001
        eng = {}
        add("Eşitleme modülü", "fail", "yüklenemedi: %s" % exc, "kurulum bozuk olabilir — yeniden kur")

    for key, label, hint in (
        ("lapse", "LAPSE (birincil motor)", "scripts/trsub/bin/lapse — kurulumda gelir"),
        ("alass", "alass (yedek motor)", "scripts/trsub/bin/alass/bin/alass-cli"),
        ("ffmpeg", "FFmpeg (gömülü altyazı çıkarma)", "scripts/trsub/bin/alass/ffmpeg/bin/ffmpeg"),
        ("ffprobe", "FFprobe (süre/iz bilgisi)", "scripts/trsub/bin/alass/ffmpeg/bin/ffprobe"),
    ):
        path = (eng.get(key) or "").strip()
        if path and os.path.isfile(path):
            try:
                size = os.path.getsize(path)
                add(label, "ok", "bulundu · %d KB" % (size // 1024), path)
            except OSError:
                add(label, "ok", "bulundu", path)
        else:
            add(label, "warn", "bulunamadı", hint)

    if not (eng.get("lapse") or eng.get("alass")):
        out["ok"] = False
        add("Eşitleme yapılabilir mi?", "fail",
            "hayır — iki motor da yok",
            "Kurulumu yeniden çalıştır (motorlar kurulum paketinde)")

    # --- desteklenen altyazı biçimleri ---
    add("Desteklenen biçimler", "ok", ".srt · .ass · .ssa · .vtt · .sub", "")

    # --- disk ---
    try:
        probe = (req.get("cache_dir") or "").strip() or _default_cache_dir()
        os.makedirs(probe, exist_ok=True)
        usage = _shutil.disk_usage(probe)
        free_gb = usage.free / (1024 ** 3)
        state = "ok" if free_gb >= 2 else ("warn" if free_gb >= 0.5 else "fail")
        add("Boş disk alanı", state, "%.1f GB boş" % free_gb,
            "" if free_gb >= 2 else "Eşitleme geçici dosya yazar — yer açın")
        out["disk_free_gb"] = round(free_gb, 2)
    except Exception as exc:  # noqa: BLE001
        add("Boş disk alanı", "warn", "ölçülemedi: %s" % exc, "")

    # --- önbellek klasörü yazılabilir mi ---
    try:
        probe_dir = (req.get("cache_dir") or "").strip() or _default_cache_dir()
        os.makedirs(probe_dir, exist_ok=True)
        testfile = os.path.join(probe_dir, ".trsub_write_test")
        with open(testfile, "w", encoding="utf-8") as f:
            f.write("ok")
        os.remove(testfile)
        add("Önbellek klasörü", "ok", "yazılabilir", probe_dir)
    except Exception as exc:  # noqa: BLE001
        add("Önbellek klasörü", "fail", "yazılamıyor: %s" % exc, "Klasör izinlerini kontrol et")

    # --- özet ---
    fails = [c for c in checks if c["state"] == "fail"]
    warns = [c for c in checks if c["state"] == "warn"]
    if fails:
        out["summary"] = "%d sorun, %d uyarı" % (len(fails), len(warns))
    elif warns:
        out["summary"] = "%d uyarı — temel işlevler çalışır" % len(warns)
    else:
        out["summary"] = "her şey yerinde"
    out["ok"] = not fails
    return out


# --- Sahne işaretleri (bookmark) -------------------------------------------
# Kullanıcının videoda işaretlediği zaman noktaları. Video dosyasının yanında
# <video>.trsub-bookmarks.json olarak tutulur; video taşınırsa birlikte gider.

def _bookmarks_path(video_path):
    return video_path + ".trsub-bookmarks.json"


def _load_bookmarks(video_path):
    p = _bookmarks_path(video_path)
    try:
        with open(p, "r", encoding="utf-8") as f:
            data = json.load(f)
        marks = data.get("marks") if isinstance(data, dict) else data
        return [m for m in (marks or []) if isinstance(m, dict)]
    except (OSError, ValueError):
        return []


def _save_bookmarks(video_path, marks):
    p = _bookmarks_path(video_path)
    try:
        with open(p, "w", encoding="utf-8") as f:
            json.dump({"version": 1, "marks": marks}, f, ensure_ascii=False, indent=1)
        return True
    except OSError as exc:
        log("işaretler yazılamadı:", exc)
        return False


def _fmt_ts(sec):
    sec = max(0, int(round(float(sec or 0))))
    return "%02d:%02d:%02d" % (sec // 3600, (sec % 3600) // 60, sec % 60)


def cmd_bookmarks(req):
    """Sahne işaretlerini listeler / ekler / siler.

    action: list | add | remove | clear
    """
    action = (req.get("action") or "list").strip().lower()
    video = (req.get("video_path") or "").strip()
    out = {"ok": True, "action": action, "marks": []}
    if not video or not os.path.isfile(video):
        return {"ok": False, "error": "yerel bir video dosyası açık olmalı"}
    marks = _load_bookmarks(video)
    if action == "add":
        try:
            t = float(req.get("time") or 0)
        except (TypeError, ValueError):
            return {"ok": False, "error": "geçersiz zaman"}
        if t <= 0:
            return {"ok": False, "error": "işaret için 0'dan büyük bir zaman gerekli"}
        label = (req.get("label") or "").strip() or _fmt_ts(t)
        # aynı saniyeye ikinci işaret koyma (yanlışlıkla çift basmayı engeller)
        for existing in marks:
            if abs(float(existing.get("time", 0)) - t) < 1.0:
                existing["display"] = _fmt_ts(existing.get("time", 0))
                out.update({"marks": marks, "already": True,
                            "path": _bookmarks_path(video)})
                return out
        marks.append({"time": round(t, 2), "label": label, "created": int(time.time())})
        marks.sort(key=lambda m: m.get("time", 0))
        if not _save_bookmarks(video, marks):
            return {"ok": False, "error": "işaret dosyası yazılamadı"}
        out["added"] = {"time": round(t, 2), "label": label}
    elif action == "remove":
        try:
            t = float(req.get("time") or -1)
        except (TypeError, ValueError):
            return {"ok": False, "error": "geçersiz zaman"}
        before = len(marks)
        marks = [m for m in marks if abs(float(m.get("time", 0)) - t) > 0.5]
        if len(marks) == before:
            return {"ok": False, "error": "bu zamanda işaret yok"}
        if not _save_bookmarks(video, marks):
            return {"ok": False, "error": "işaret dosyası yazılamadı"}
    elif action == "clear":
        marks = []
        if not _save_bookmarks(video, marks):
            return {"ok": False, "error": "işaret dosyası yazılamadı"}
    for m in marks:
        m["display"] = _fmt_ts(m.get("time", 0))
    out["marks"] = marks
    out["path"] = _bookmarks_path(video)
    return out


# --- İzleme geçmişi ve favoriler (#12) -------------------------------------
# mpv'nin watch-later dosyaları zaten "kaldığın yer"i tutuyor; burada onu
# görünür bir listeye çeviriyoruz. Favoriler ayrı bir JSON'da tutulur.

def _mpv_root(cfg):
    """trsub.conf yolu .../script-opts/trsub.conf → mpv kök dizini."""
    conf = (cfg.get("_conf_path") or "").strip()
    if not conf:
        return os.path.expanduser(os.path.join("~", ".config", "mpv"))
    d = os.path.dirname(conf)
    if os.path.basename(d).lower() == "script-opts":
        return os.path.dirname(d)
    return d


def _history_dir(cfg):
    # mpv watch-later klasörü: mpv.conf'ta watch-later-directory yoksa
    # config dizinindeki watch_later klasörü kullanılır.
    base = _mpv_root(cfg)
    for cand in ("watch_later", os.path.join("cache", "watch_later")):
        p = os.path.join(base, cand)
        if os.path.isdir(p):
            return p
    return os.path.join(base, "watch_later")


def _favorites_path(cfg):
    return os.path.join(_mpv_root(cfg), "trsub-favorites.json")


def _read_kv_file(path):
    """watch-later dosyası: 'anahtar=değer' satırları (# ile yorum)."""
    out = {}
    try:
        with open(path, "r", encoding="utf-8", errors="replace") as f:
            for line in f:
                line = line.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                k, v = line.split("=", 1)
                out[k.strip()] = v.strip()
    except OSError:
        return {}
    return out


def _load_favorites(cfg):
    try:
        with open(_favorites_path(cfg), "r", encoding="utf-8") as f:
            data = json.load(f)
        return [x for x in (data.get("items") or []) if isinstance(x, dict)]
    except (OSError, ValueError):
        return []


def _save_favorites(cfg, items):
    try:
        with open(_favorites_path(cfg), "w", encoding="utf-8") as f:
            json.dump({"version": 1, "items": items}, f, ensure_ascii=False, indent=1)
        return True
    except OSError as exc:
        log("favoriler yazılamadı:", exc)
        return False


def _fmt_pos(sec):
    try:
        sec = float(sec)
    except (TypeError, ValueError):
        return ""
    if sec <= 1:
        return ""
    total = int(sec)
    return "%d:%02d:%02d" % (total // 3600, (total % 3600) // 60, total % 60)


def cmd_history(req):
    """İzleme geçmişi (kaldığın yer) ve favoriler.

    action: list | favorite_add | favorite_remove | resume
    """
    cfg = dict(req.get("config") or {})
    action = (req.get("action") or "list").strip().lower()
    out = {"ok": True, "action": action}

    favorites = _load_favorites(cfg)
    fav_paths = {os.path.normcase(os.path.normpath(x.get("path", ""))) for x in favorites}

    history = []
    if action in ("list", "favorite_add", "favorite_remove"):
        hdir = _history_dir(cfg)
        try:
            names = os.listdir(hdir)
        except OSError:
            names = []
        for name in names:
            p = os.path.join(hdir, name)
            if not os.path.isfile(p):
                continue
            kv = _read_kv_file(p)
            title = kv.get("media-title") or kv.get("filename") or name
            # watch-later dosyası izinli değilse (dosyanın kendisi videonun yolu)
            video = kv.get("path") or ""
            history.append({
                "title": title,
                "video": video,
                "pos": kv.get("start") or "",
                "display_pos": _fmt_pos(kv.get("start")),
                "seen": kv.get("watch-later-version") or "",
                "key": name,
                "is_favorite": os.path.normcase(os.path.normpath(video)) in fav_paths if video else False,
            })
        history.sort(key=lambda x: x.get("title", "").lower())
        out["history"] = history[:40]
        out["history_total"] = len(history)

    if action == "favorite_add":
        video = (req.get("video_path") or "").strip()
        if not video:
            return {"ok": False, "error": "favori için açık bir video gerekli"}
        norm = os.path.normcase(os.path.normpath(video))
        if any(os.path.normcase(os.path.normpath(x.get("path", ""))) == norm for x in favorites):
            out["already"] = True
        else:
            favorites.append({"path": video,
                              "title": (req.get("title") or os.path.basename(video)).strip(),
                              "added": int(time.time())})
            if not _save_favorites(cfg, favorites):
                return {"ok": False, "error": "favori dosyası yazılamadı"}
    elif action == "favorite_remove":
        video = (req.get("video_path") or "").strip()
        norm = os.path.normcase(os.path.normpath(video)) if video else ""
        before = len(favorites)
        favorites = [x for x in favorites
                     if os.path.normcase(os.path.normpath(x.get("path", ""))) != norm]
        if len(favorites) == before:
            return {"ok": False, "error": "bu video favorilerde yok"}
        if not _save_favorites(cfg, favorites):
            return {"ok": False, "error": "favori dosyası yazılamadı"}

    out["favorites"] = favorites
    out["favorites_path"] = _favorites_path(cfg)
    return out


HANDLERS = {"search": cmd_search, "download": cmd_download, "parse": cmd_parse,
            "providers": cmd_providers, "set_option": cmd_set_option, "sync": cmd_sync,
            "resync": cmd_resync, "probe_subs": cmd_probe_subs, "extract_subs": cmd_extract_subs,
            "restore_backup": cmd_restore_backup, "check_language": cmd_set_machine,
            "diagnose": cmd_diagnose, "bookmarks": cmd_bookmarks, "history": cmd_history}


def cli(argv):
    import argparse
    ap = argparse.ArgumentParser(prog="trsub", description="mpv Türkçe altyazı arayıcı — komut satırı/test modu")
    sub = ap.add_subparsers(dest="cmd")
    s = sub.add_parser("search", help="dosya adı / başlık ile ara")
    s.add_argument("name")
    s.add_argument("--providers", "-p", default="", help="virgülle ayrılmış sağlayıcı listesi")
    s.add_argument("--conf", "-c", default=None)
    s.add_argument("--json", action="store_true")
    s.add_argument("--get", type=int, default=0, help="N. sonucu indir")
    s.add_argument("--dest", default=".", help="--get için hedef klasör")
    p = sub.add_parser("parse", help="dosya adını çözümle")
    p.add_argument("name")
    t = sub.add_parser("selftest", help="ortam ve site erişim testi")
    t.add_argument("--conf", "-c", default=None)
    sub.add_parser("providers")
    a = ap.parse_args(argv)

    if a.cmd == "parse":
        q = parse_media({"path": a.name, "filename": os.path.basename(a.name), "dir": os.path.dirname(os.path.abspath(a.name)) if os.path.exists(a.name) else ""})
        print(json.dumps(q.to_dict(), ensure_ascii=False, indent=2))
        return 0
    if a.cmd == "providers":
        print(json.dumps(cmd_providers({}), ensure_ascii=False, indent=2))
        return 0
    if a.cmd == "selftest":
        return selftest(_load_conf(a.conf))
    if a.cmd == "search":
        cfg = _load_conf(a.conf)
        requested_provs = [x.strip().lower() for x in (a.providers or cfg.get("providers") or ",".join(providers.ALL)).split(",") if x.strip()]
        provs = [name for name in requested_provs if name in providers.ALL]
        retired = [name for name in requested_provs if name not in providers.ALL]
        if retired and not a.json:
            print("Etkin olmayan/kaldırılmış kaynaklar atlandı: %s" % ", ".join(retired), file=sys.stderr)
        if not provs:
            message = "İstenen sağlayıcıların hiçbiri etkin değil: %s" % (", ".join(retired) or "boş liste")
            if a.json:
                print(json.dumps([{"ok": False, "provider": ",".join(retired), "status": "error",
                                   "error": message, "results": [], "total": 0}], ensure_ascii=False, indent=2))
            else:
                print(message, file=sys.stderr)
            return 2
        exists = os.path.exists(a.name)
        media = {"path": os.path.abspath(a.name) if exists else a.name, "filename": os.path.basename(a.name),
                 "dir": os.path.dirname(os.path.abspath(a.name)) if exists else "", "is_url": False}
        cache_dir = _default_cache_dir()
        reqs = [{"cmd": "search", "provider": pn, "media": media, "config": cfg, "cache_dir": cache_dir} for pn in provs]
        t0 = time.time()
        with ThreadPoolExecutor(max_workers=len(reqs) or 1) as ex:
            outs = list(ex.map(cmd_search, reqs))
        if a.json:
            print(json.dumps(outs, ensure_ascii=False, indent=2))
            return 0
        if outs:
            print("Sorgu : %s" % outs[0].get("display"))
            qd = outs[0].get("query") or {}
            print("Çözüm : başlık=%r yıl=%s sezon=%s bölüm=%s kaynak=%s çöz=%s grup=%s anime=%s" % (
                qd.get("title"), qd.get("year"), qd.get("season"), qd.get("episode"), qd.get("source"),
                qd.get("resolution"), qd.get("group"), qd.get("is_anime")))
        flat = []
        for o in outs:
            st = o.get("status")
            extra = ""
            if st == "error":
                extra = "  ✗ " + (o.get("error") or "")
            elif st == "skipped":
                extra = "  – " + (o.get("note") or "")
            print("\n[%s] %d sonuç (%.1fs)%s" % (o.get("label"), o.get("total", 0), o.get("elapsed", 0), extra))
            for it in o.get("results") or []:
                flat.append(it)
                flags = []
                if it.get("hi"):
                    flags.append("HI")
                if it.get("machine"):
                    flags.append("MT")
                if it.get("pack"):
                    flags.append("PAKET")
                if it.get("browser_only"):
                    flags.append("TARAYICI")
                print("  %3d. %4d  %-70s %s %s %s" % (len(flat), it.get("score", 0), (it.get("release") or "")[:70],
                                                   ("(" + it["author"] + ")") if it.get("author") else "",
                                                   ("fps:%s" % it["fps"]) if it.get("fps") else "",
                                                   ("[" + ",".join(flags) + "]") if flags else ""))
        print("\nToplam %d sonuç, %.1fs" % (len(flat), time.time() - t0))
        if a.get and 0 < a.get <= len(flat):
            it = flat[a.get - 1]
            print("\nİndiriliyor: [%s] %s" % (it.get("label"), it.get("release")))
            media2 = dict(media)
            media2["dir"] = os.path.abspath(a.dest)
            r = cmd_download({"cmd": "download", "item": it, "media": media2, "config": cfg, "cache_dir": cache_dir})
            print(json.dumps(r, ensure_ascii=False, indent=2))
        return 0
    ap.print_help()
    return 1


def selftest(cfg):
    print("trsub backend v%s — Python %s (%s)" % (VERSION, sys.version.split()[0], sys.platform))
    print("Yapılandırma: %s" % (cfg.get("_conf_path") or "bulunamadı (varsayılanlar)"))
    tools = archive_tools()
    print("Arşiv araçları: %s" % (", ".join("%s=%s" % t for t in tools) or "YOK — RAR için 7-Zip kur"))
    _ff = find_ffmpeg(cfg)
    _ffp = find_ffprobe(cfg)
    print("ffmpeg: %s | ffprobe: %s%s" % (
        _ff or "YOK — gömülü altyazı çıkarma devre dışı",
        _ffp or "YOK",
        "" if (_ff and _ffp) else "  (mpv klasörüne ffmpeg.exe koy veya trsub.conf: ffmpeg_path=)"))
    print("AltyaziDB API anahtarı: %s" % ("var" if cfg.get("altyazidb_api_key") else "yok (anahtarsız adaptör kullanılır)"))
    print("SubDL anahtarı: %s | SubSource anahtarı: %s | OpenSubtitles: %s" % (
        "var" if cfg.get("subdl_api_key") else "yok (ücretsiz)",
        "var" if cfg.get("subsource_api_key") else "yok (kişisel anahtar gerekir)",
        "REST API v1 (anahtarlı)" if cfg.get("opensubtitles_api_key") else "Stremio v3 (anahtarsız)"))
    http = Http(cfg)
    sites = [
        ("v3-cinemeta.strem.io (IMDb)", "https://v3-cinemeta.strem.io/catalog/movie/top/search=Ballerina.json"),
        ("altyazidb.online", "https://altyazidb.online/manifest.json"),
        ("altyazidb.com (resmî API)", "https://altyazidb.com/api/v1/me"),
        ("opensubtitles-v3.strem.io", "https://opensubtitles-v3.strem.io/manifest.json"),
        ("turkcealtyazi.org", "https://turkcealtyazi.org/"),
        ("yifysubtitles.ch", "https://yifysubtitles.ch/movie-imdb/tt0468569"),
        ("api.gestdown.info", "https://api.gestdown.info/shows/search/Severance"),
        ("api.anizium.co (arama)", "https://api.anizium.co/page/search?value=Frieren"),
        ("subtitlecat.com", "https://www.subtitlecat.com/"),
        ("api.subdl.com", "https://api.subdl.com/api/v1/subtitles?api_key=x&film_name=test"),
        ("api.subsource.net (API key may be required)", "https://api.subsource.net/api/v1/movies/search?searchType=text&q=test&type=movie"),
    ]
    print("\nSite erişimi:")

    def probe(s):
        name, url = s
        t0 = time.time()
        try:
            r = http.get(url, timeout=12)
            return name, "OK (%d, %.1fs)" % (r.status, time.time() - t0)
        except core.HttpError as e:
            return name, "HTTP %s (%.1fs) — erişilebilir" % (e.code, time.time() - t0)
        except Exception as e:
            return name, "HATA: %s" % str(e)[:120]

    with ThreadPoolExecutor(max_workers=8) as ex:
        for name, res in ex.map(probe, sites):
            print("  %-38s %s" % (name, res))
    print("\nDNS çözülemedi hatası alan siteler büyük ihtimalle erişime engelli: DNS'i 1.1.1.1 yap veya proxy ayarla.")
    return 0


def main():
    if len(sys.argv) > 1 and sys.argv[1] in ("search", "parse", "selftest", "providers", "-h", "--help"):
        sys.exit(cli(sys.argv[1:]))
    # mpv modu: stdin'den JSON istek (veya argümanla dosya yolu)
    raw = ""
    if len(sys.argv) > 1 and os.path.isfile(sys.argv[1]):
        with open(sys.argv[1], "r", encoding="utf-8") as f:
            raw = f.read()
        try:
            os.remove(sys.argv[1])
        except Exception:
            pass
    else:
        raw = sys.stdin.read()
    try:
        req = json.loads(raw or "{}")
    except Exception as e:
        print(json.dumps({"ok": False, "error": "istek okunamadı: %s" % e}))
        return
    try:
        resp = handle(req)
    except Exception as e:
        log("".join(traceback.format_exception(type(e), e, e.__traceback__)))
        resp = {"ok": False, "error": "%s: %s" % (type(e).__name__, str(e)[:200])}
    sys.stdout.write(json.dumps(resp, ensure_ascii=False))
    sys.stdout.flush()


if __name__ == "__main__":
    main()
