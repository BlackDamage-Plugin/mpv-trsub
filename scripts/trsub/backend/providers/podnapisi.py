# -*- coding: utf-8 -*-
"""Podnapisi.NET — anahtar gerektirmeyen XML arama (subliminal ile aynı uç nokta)."""
import urllib.parse
import xml.etree.ElementTree as ET

from core import ProviderError, SkipProvider, to_int, to_float, title_matches, is_cloudflare_challenge

NAME = "podnapisi"
LABEL = "Podnapisi"
BASE = "https://www.podnapisi.net/subtitles/"


def search(http, q, cfg):
    if not q.title:
        return []
    params = {"sXML": 1, "sL": "tr", "sK": q.title}
    if q.episode is not None:
        if q.season is not None:
            params["sTS"] = q.season
        params["sTE"] = q.episode
    elif q.year:
        params["sY"] = q.year
    url = BASE + "search/old?" + urllib.parse.urlencode(params)
    try:
        r = http.get(url, headers={"Accept": "application/xml,text/xml,*/*"})
    except ProviderError as e:
        if "dns" in str(e).lower():
            raise SkipProvider("DNS engelli (BTK) — 1.1.1.1 veya proxy") from None
        raise
    body = r.body
    if is_cloudflare_challenge(body[:5000].decode("utf-8", "ignore")):
        raise ProviderError("Podnapisi: Cloudflare doğrulaması")
    try:
        root = ET.fromstring(body)
    except ET.ParseError:
        raise ProviderError("Podnapisi: beklenmeyen yanıt (XML değil)")

    items = []
    for sub in root.iter("subtitle"):
        def g(tag, default=""):
            el = sub.find(tag)
            return (el.text or "").strip() if el is not None and el.text else default
        pid = g("pid")
        if not pid:
            continue
        lang = g("language")
        if lang and lang.lower() not in ("tr", "tur", "tr-tr", "turkish"):
            continue
        title = g("title")
        releases = [x for x in g("release").split() if x]
        rel = releases[0] if releases else title
        flags = g("flags")
        se = to_int(g("tvSeason")) or None
        ep = to_int(g("tvEpisode")) or None
        if q.episode is not None and ep is not None and ep != q.episode:
            continue
        if not (title_matches(q, title) or any(title_matches(q, x) for x in releases)):
            continue
        items.append({
            "provider": NAME,
            "id": pid,
            "release": rel,
            "releases": releases[1:],
            "title": title,
            "year": to_int(g("year")),
            "author": g("uploaderName"),
            "fps": to_float(g("fps")) or None,
            "hi": "n" in flags,
            "machine": False,
            "pack": False,
            "season": se if (se or 0) > 0 else None,
            "episode": ep if (ep or 0) > 0 else None,
            "downloads": to_int(g("downloads"), 0),
            "url": BASE + pid + "/download?container=zip",
            "page": g("url") or ("https://www.podnapisi.net/subtitles/" + pid),
            "note": "",
        })
    return items


def download(http, item, cfg):
    r = http.get(item["url"], referer=item.get("page") or "https://www.podnapisi.net/")
    return r.body, r.filename or "podnapisi.zip"
