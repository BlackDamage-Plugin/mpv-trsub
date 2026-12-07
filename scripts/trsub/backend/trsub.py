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
                  safe_name, episode_in_name, log, archive_tools, sniff, SUB_EXTS)
import providers  # noqa: E402

VERSION = "1.1.5"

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


HANDLERS = {"search": cmd_search, "download": cmd_download, "parse": cmd_parse,
            "providers": cmd_providers, "set_option": cmd_set_option, "sync": cmd_sync}


def handle(req):
    cmd = (req.get("cmd") or "").lower()
    fn = HANDLERS.get(cmd)
    if not fn:
        return {"ok": False, "error": "bilinmeyen komut: %s" % cmd}
    return fn(req)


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
