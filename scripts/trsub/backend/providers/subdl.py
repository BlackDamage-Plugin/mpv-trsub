# -*- coding: utf-8 -*-
"""SubDL — resmi API (ücretsiz anahtar: https://subdl.com/panel/api)."""
import urllib.parse

from core import ProviderError, SkipProvider, to_int, log

NAME = "subdl"
LABEL = "SubDL"
API = "https://api.subdl.com/api/v1/subtitles"
DL = "https://dl.subdl.com"


def _query(http, key, q, with_year=True, with_season=True):
    params = {
        "api_key": key,
        "languages": "TR",
        "subs_per_page": 30,
        "releases": 1,
        "client": "custom_integration",
    }
    if q.is_series or q.episode is not None:
        params["type"] = "tv"
        if q.season is not None and with_season:
            params["season_number"] = q.season
        if q.episode is not None:
            params["episode_number"] = q.episode
    else:
        params["type"] = "movie"
        if q.year and with_year:
            params["year"] = q.year
    params["film_name"] = q.title
    data = http.get_json(API + "?" + urllib.parse.urlencode(params),
                         headers={"Accept": "application/json"})
    if not data.get("status"):
        err = str(data.get("error") or "bilinmeyen hata")
        if "not found" in err.lower() or "no result" in err.lower():
            return [], data
        raise ProviderError("SubDL: " + err)
    return data.get("subtitles") or [], data


def search(http, q, cfg):
    key = (cfg.get("subdl_api_key") or "").strip()
    if not key:
        raise SkipProvider("API anahtarı yok — subdl.com/panel/api (ücretsiz) → trsub.conf: subdl_api_key=")
    if not q.title:
        return []

    subs, data = _query(http, key, q)
    if not subs and q.year and not q.is_series:
        subs, data = _query(http, key, q, with_year=False)
    if not subs and q.is_series and q.season is not None:
        # anime'de sezon numarası çoğu zaman tutmaz → sezonsuz dene
        subs, data = _query(http, key, q, with_season=False)

    movie = (data.get("results") or [{}])[0] if data else {}
    items = []
    for s in subs:
        author = (s.get("author") or "").strip()
        rel = s.get("release_name") or s.get("name") or ""
        ep = to_int(s.get("episode"))
        se = to_int(s.get("season"))
        pack = bool(s.get("full_season"))
        if q.episode is not None and ep is not None and ep != q.episode and not pack:
            continue
        item = {
            "provider": NAME,
            "id": s.get("url") or "",
            "release": rel,
            "releases": [r for r in (s.get("releases") or []) if isinstance(r, str)],
            "title": movie.get("name") or q.title,
            "year": to_int(movie.get("year")),
            "author": author,
            "fps": s.get("fps"),
            "hi": bool(s.get("hi")),
            "machine": author.lower() in ("subdl_ai", "subdl", "subdl ai", "ai") or "ai translated" in rel.lower(),
            "pack": pack,
            "season": se,
            "episode": None if pack else ep,
            "url": DL + s.get("url", "") if s.get("url") else "",
            "page": ("https://subdl.com" + s["subtitlePage"]) if s.get("subtitlePage") else "https://subdl.com",
            "note": "",
        }
        if not item["url"]:
            continue
        items.append(item)
    return items


def download(http, item, cfg):
    r = http.get(item["url"], headers={"Accept": "*/*"})
    if r.status != 200 or not r.body:
        raise ProviderError("SubDL indirme başarısız")
    return r.body, r.filename or "subdl.zip"
