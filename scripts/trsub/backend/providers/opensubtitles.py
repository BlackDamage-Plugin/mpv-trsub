# -*- coding: utf-8 -*-
"""
OpenSubtitles — varsayılan olarak Stremio OpenSubtitles v3 (API anahtarı ve giriş gerekmez,
hash + dosya adı destekli) kullanır. trsub.conf'ta opensubtitles_api_key girilmişse resmî
OpenSubtitles.com REST API v1'i kullanır.
"""
import json
import os
import re
import time
import urllib.parse

from core import (ProviderError, SkipProvider, HttpError, to_int, resolve_imdb_id,
                  stremio_id_for, episode_in_name, log)

NAME = "opensubtitles"
LABEL = "OpenSubtitles"
API = "https://api.opensubtitles.com/api/v1"
STREMIO_BASE = "https://opensubtitles-v3.strem.io"
APP_UA = "trsub v1.0"


def _headers(cfg, token=None):
    h = {
        "Api-Key": (cfg.get("opensubtitles_api_key") or "").strip(),
        "User-Agent": APP_UA,
        "Accept": "application/json",
        "Content-Type": "application/json",
    }
    if token:
        h["Authorization"] = "Bearer " + token
    return h


def _encode_seg(s):
    return urllib.parse.quote(str(s), safe="")


def _search_stremio(http, q, cfg):
    imdb_id = resolve_imdb_id(http, q, cfg)
    if not imdb_id:
        return []
    stype, sid = stremio_id_for(imdb_id, q)
    enc_sid = ":".join(_encode_seg(p) for p in sid.split(":"))

    extras = []
    if q.moviehash:
        extras.append("videoHash=" + q.moviehash)
    if q.filesize:
        extras.append("videoSize=%d" % q.filesize)
    if q.filename:
        extras.append("filename=" + _encode_seg(q.filename))
    extra_str = "&".join(extras)

    urls = []
    if extra_str:
        urls.append("%s/subtitles/%s/%s/%s.json" % (STREMIO_BASE, stype, enc_sid, extra_str))
    urls.append("%s/subtitles/%s/%s.json" % (STREMIO_BASE, stype, enc_sid))

    data = None
    for i, u in enumerate(urls):
        try:
            data = http.get_json(u, headers={"Accept": "application/json"})
            if data and (data.get("subtitles") or []):
                break
        except HttpError as e:
            if i == 0 and len(urls) > 1 and e.code in (400, 404, 422):
                continue
            raise
    if not data:
        return []

    items = []
    seen = set()
    for sub in data.get("subtitles") or []:
        lang = str(sub.get("lang") or "").strip().lower()
        if lang not in ("tur", "tr", "turkish", "tr-tr"):
            continue
        url = (sub.get("url") or "").strip()
        if not url:
            continue
        sid_item = str(sub.get("id") or url)
        if sid_item in seen:
            continue
        seen.add(sid_item)

        rel = (sub.get("movieReleaseName") or sub.get("subtitleFileName")
               or sub.get("releaseInfo") or sub.get("title") or q.title).strip()
        fname = (sub.get("subtitleFileName") or "").strip()
        se_api = to_int(sub.get("season")) or None
        ep_api = to_int(sub.get("episode")) or None
        se, ep = episode_in_name(rel)
        if ep is None and fname:
            se, ep = episode_in_name(fname)
        if se is None:
            se = se_api
        if ep is None:
            ep = ep_api
        if q.episode is not None:
            if ep is not None and ep != q.episode:
                continue
            if se is not None and q.season is not None and se != q.season:
                continue
            if ep is None:
                ep = q.episode
            if se is None and q.season is not None:
                se = q.season

        fm = to_int(sub.get("fpsMilli"))
        fps = round(fm / 1000.0, 3) if (fm and fm > 0) else None

        rels = [fname] if (fname and fname != rel) else []
        items.append({
            "provider": NAME,
            "id": sid_item,
            "release": rel,
            "releases": rels,
            "filename": fname or (rel + ".srt"),
            "title": q.title,
            "year": q.year,
            "author": "",
            "fps": fps,
            "hi": bool(re.search(r"(?i)\b(hi|sdh)\b", rel + " " + fname)),
            "machine": False,
            "pack": False,
            "season": se,
            "episode": ep,
            "downloads": 0,
            "hash_match": bool(sub.get("m") == "h" or sub.get("matchedBy") == "moviehash"),
            "url": url,
            "page": "https://www.opensubtitles.org/en/subtitles/" + sid_item if sid_item.isdigit() else "https://www.opensubtitles.com",
            "note": "",
        })
    return items


def search(http, q, cfg):
    key = (cfg.get("opensubtitles_api_key") or "").strip()
    if not key:
        return _search_stremio(http, q, cfg)
    if not q.title and not q.moviehash:
        return []

    params = {"languages": "tr", "order_by": "download_count", "order_direction": "desc"}
    if q.title:
        params["query"] = q.title
    if q.moviehash:
        params["moviehash"] = q.moviehash
    if q.is_series or q.episode is not None:
        params["type"] = "episode"
        if q.season is not None:
            params["season_number"] = q.season
        if q.episode is not None:
            params["episode_number"] = q.episode
    else:
        params["type"] = "movie"
        if q.year:
            params["year"] = q.year

    url = API + "/subtitles?" + urllib.parse.urlencode(params)
    try:
        data = http.get_json(url, headers=_headers(cfg))
    except HttpError as e:
        if e.code in (401, 403):
            raise ProviderError("OpenSubtitles: API anahtarı reddedildi (401/403) — anahtarı kontrol et")
        raise
    items = []
    for d in data.get("data") or []:
        a = d.get("attributes") or {}
        files = a.get("files") or []
        if not files:
            continue
        fd = a.get("feature_details") or {}
        rel = a.get("release") or files[0].get("file_name") or ""
        ep = to_int(fd.get("episode_number"))
        se = to_int(fd.get("season_number"))
        if q.episode is not None and ep is not None and ep != q.episode:
            continue
        up = a.get("uploader") or {}
        items.append({
            "provider": NAME,
            "id": str(files[0].get("file_id")),
            "release": rel,
            "releases": [f.get("file_name") for f in files[1:] if f.get("file_name")],
            "title": fd.get("movie_name") or fd.get("title") or q.title,
            "year": to_int(fd.get("year")),
            "author": up.get("name") or "",
            "fps": a.get("fps") or None,
            "hi": bool(a.get("hearing_impaired")),
            "machine": bool(a.get("machine_translated") or a.get("ai_translated")),
            "pack": False,
            "season": se,
            "episode": ep,
            "downloads": to_int(a.get("download_count"), 0),
            "hash_match": bool(a.get("moviehash_match")),
            "url": "",
            "page": a.get("url") or "https://www.opensubtitles.com",
            "note": "hash eşleşmesi" if a.get("moviehash_match") else "",
        })
    return items


def _token_path(cfg):
    d = cfg.get("_cache_dir") or ""
    return os.path.join(d, "opensubtitles_token.json") if d else ""


def _login(http, cfg):
    user = (cfg.get("opensubtitles_username") or "").strip()
    pwd = (cfg.get("opensubtitles_password") or "").strip()
    if not user or not pwd:
        return None
    tp = _token_path(cfg)
    if tp and os.path.isfile(tp):
        try:
            with open(tp, "r", encoding="utf-8") as f:
                t = json.load(f)
            if t.get("user") == user and time.time() - float(t.get("ts", 0)) < 20 * 3600 and t.get("token"):
                return t["token"]
        except Exception:
            pass
    body = json.dumps({"username": user, "password": pwd})
    try:
        r = http.post(API + "/login", body, headers=_headers(cfg))
        data = r.json()
    except HttpError as e:
        if e.code in (401, 403):
            raise ProviderError("OpenSubtitles giriş başarısız — kullanıcı adı/şifre kontrol et")
        raise
    token = data.get("token")
    if not token:
        raise ProviderError("OpenSubtitles token alınamadı: %s" % (data.get("message") or data))
    if tp:
        try:
            with open(tp, "w", encoding="utf-8") as f:
                json.dump({"user": user, "token": token, "ts": time.time()}, f)
        except Exception:
            pass
    return token


def download(http, item, cfg):
    direct = (item.get("url") or "").strip()
    if direct.startswith("http://") or direct.startswith("https://"):
        f = http.get(direct, headers={"Accept": "*/*"})
        if not f.body or b"<html" in f.body[:400].lower():
            raise ProviderError("OpenSubtitles: altyazı dosyası yerine hata sayfası döndü")
        name = f.filename or (item.get("release") or "opensubtitles") + ".srt"
        if not re.search(r"\.(srt|ass|ssa|vtt|sub|zip|rar|gz)$", name, re.I):
            name += ".srt"
        return f.body, name
    token = _login(http, cfg)
    body = json.dumps({"file_id": int(item["id"]), "sub_format": "srt"})
    try:
        r = http.post(API + "/download", body, headers=_headers(cfg, token))
        data = r.json()
    except HttpError as e:
        if e.code in (401, 403):
            raise ProviderError("OpenSubtitles indirme için giriş gerekli — trsub.conf'a opensubtitles_username / _password ekle")
        if e.code == 406:
            raise ProviderError("OpenSubtitles günlük indirme kotası doldu")
        raise
    link = data.get("link")
    if not link:
        raise ProviderError("OpenSubtitles: %s" % (data.get("message") or "indirme linki alınamadı"))
    f = http.get(link)
    name = data.get("file_name") or f.filename or "opensubtitles.srt"
    return f.body, name
