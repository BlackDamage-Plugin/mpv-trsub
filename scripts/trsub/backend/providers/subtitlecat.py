# -*- coding: utf-8 -*-
"""
SubtitleCat — arama sayfası + her sonucun sayfasında hazır Türkçe (.srt) var mı bakar.
Not: Buradaki Türkçe altyazıların çoğu makine çevirisidir; menüde [MT] olarak işaretlenir
ve puanı düşürülür. İnsan çevirisi bulunamayınca "hiç yoktan iyidir" seçeneği.
"""
import re
import urllib.parse
from concurrent.futures import ThreadPoolExecutor

from core import ProviderError, title_matches, episode_in_name, html_unescape, to_int

NAME = "subtitlecat"
LABEL = "SubtitleCat"
BASE = "https://www.subtitlecat.com"
MAX_PAGES = 8


def search(http, q, cfg):
    if not q.title:
        return []
    terms = q.title
    if q.episode is not None:
        if q.season is not None:
            terms += " S%02dE%02d" % (q.season, q.episode)
    elif q.year:
        terms += " %d" % q.year
    url = BASE + "/index.php?search=" + urllib.parse.quote_plus(terms)
    html = http.get_text(url)
    rows = re.findall(r'href="(/?subs/(\d+)/([^"]+)\.html)"', html)
    if not rows and q.episode is not None and q.season is not None:
        # sezon/bölüm olmadan tekrar
        html = http.get_text(BASE + "/index.php?search=" + urllib.parse.quote_plus(q.title))
        rows = re.findall(r'href="(/?subs/(\d+)/([^"]+)\.html)"', html)

    cands = []
    seen = set()
    for href, sid, name in rows:
        href = "/" + href.lstrip("/")
        name_dec = html_unescape(urllib.parse.unquote(name))
        if href in seen:
            continue
        seen.add(href)
        if not title_matches(q, name_dec):
            continue
        if q.episode is not None:
            se, ep = episode_in_name(name_dec)
            if ep is not None and ep != q.episode:
                continue
            if se is not None and q.season is not None and se != q.season:
                continue
        # indirme sayısı (satırda "Downloads<N> downloads")
        cands.append((href, name_dec))
        if len(cands) >= MAX_PAGES:
            break
    if not cands:
        return []

    def fetch(c):
        href, name_dec = c
        try:
            page = http.get_text(BASE + href)
        except Exception as e:
            return None
        m = re.search(r'href="([^"]+-tr\.srt)"', page)
        if not m:
            return None
        dl = html_unescape(m.group(1))
        if dl.startswith("/"):
            dl = BASE + urllib.parse.quote(dl, safe="/:%-_.")
        elif not dl.startswith("http"):
            dl = BASE + "/" + urllib.parse.quote(dl.lstrip("/"), safe="/:%-_.")
        else:
            p = urllib.parse.urlsplit(dl)
            dl = urllib.parse.urlunsplit((p.scheme, p.netloc, urllib.parse.quote(p.path, safe="/:%-_."), p.query, p.fragment))
        # orijinal dil Türkçe mi? ("translated from X" yoksa)
        machine = True
        if re.search(r"(?i)original.{0,40}turkish|turkish.{0,40}original", page):
            machine = False
        return {
            "provider": NAME,
            "id": href,
            "release": name_dec,
            "releases": [],
            "title": q.title,
            "year": None,
            "author": "",
            "fps": None,
            "hi": False,
            "machine": machine,
            "pack": False,
            "season": None,
            "episode": None,
            "downloads": 0,
            "url": dl,
            "page": BASE + href,
            "note": "makine çevirisi olabilir",
        }

    items = []
    with ThreadPoolExecutor(max_workers=4) as ex:
        for it in ex.map(fetch, cands):
            if it:
                items.append(it)
    return items


def download(http, item, cfg):
    r = http.get(item["url"], referer=item.get("page"))
    if not r.body or b"<html" in r.body[:300].lower():
        raise ProviderError("SubtitleCat: altyazı dosyası yerine sayfa döndü")
    return r.body, r.filename or "subtitlecat.srt"
