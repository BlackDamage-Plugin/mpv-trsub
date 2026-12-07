# -*- coding: utf-8 -*-
"""AnimeKalesi — Türkçe anime bölüm altyazıları (site kazıma, anahtarsız)."""
import html
import re
import urllib.parse

from core import ProviderError, title_matches

NAME = "animekalesi"
LABEL = "AnimeKalesi"
BASE = "https://animekalesi.com"


def _clean(value):
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", value or ""))).strip()


def _episode_num(text):
    m = re.search(r"(?:s\s*0*(\d{1,2})\s*e\s*0*(\d{1,3})|(?:^|\s)(\d{1,3})\s*\.\s*b[oö]l[uü]m|(?:^|\s)e\s*0*(\d{1,3})\b)", text or "", re.I)
    if not m:
        return None, None
    if m.group(2):
        return int(m.group(1)), int(m.group(2))
    return 1, int(m.group(3) or m.group(4))


def search(http, q, cfg):
    del cfg
    if not q.is_anime or q.episode is None or not q.title:
        return []
    index = http.get_text(BASE + "/tum-anime-serileri.html")
    series = []
    for href, label in re.findall(r'<a\b[^>]*href=["\']([^"\']*bolumler-\d+[^"\']*)["\'][^>]*>(.*?)</a>', index or "", re.I | re.S):
        title = _clean(label)
        if title and title_matches(q, title):
            series.append((href, title))
    out, seen = [], set()
    for series_href, title in series[:4]:
        # Series overview and subtitle listing share the same numeric ID/slug.
        listing_path = re.sub(r"bolumler-", "altyazib-", urllib.parse.urlsplit(series_href).path, count=1)
        listing_url = urllib.parse.urljoin(BASE + "/", listing_path)
        listing = http.get_text(listing_url, headers={"Referer": BASE + "/tum-anime-serileri.html"})
        ep_links = re.findall(r'<a\b[^>]*href=["\']([^"\']*indir_bolum-\d+[^"\']*)["\'][^>]*title=["\']([^"\']+)["\'][^>]*>', listing or "", re.I)
        if not ep_links:
            ep_links = [(href, label) for href, label in re.findall(r'<a\b[^>]*href=["\']([^"\']*indir_bolum-\d+[^"\']*)["\'][^>]*>(.*?)</a>', listing or "", re.I | re.S)]
        for ep_href, label in ep_links:
            label = _clean(label)
            season, episode = _episode_num(label)
            if episode is None:
                continue
            if q.season is not None and season is not None and int(q.season) != season:
                continue
            if int(q.episode) != episode:
                continue
            page_url = urllib.parse.urljoin(BASE + "/", html.unescape(ep_href))
            ep_page = http.get_text(page_url)
            # The site identifies a distinct Turkish subtitle download route (sa-ID-indir).
            dm = re.search(r'href=["\']([^"\']*/?sa-\d+-indir[^"\']*)["\'][^>]*>[^<]*(?:altyaz|subtitle)', ep_page or "", re.I | re.S)
            if not dm:
                dm = re.search(r'href=["\']([^"\']*/?sa-\d+-indir[^"\']*)["\']', ep_page or "", re.I)
            if not dm:
                continue
            download_url = urllib.parse.urljoin(BASE + "/", html.unescape(dm.group(1)))
            sid_m = re.search(r"sa-(\d+)-indir", download_url)
            sid = sid_m.group(1) if sid_m else download_url
            if sid in seen:
                continue
            seen.add(sid)
            release = "%s S%02dE%02d — %s" % (title, int(season or 1), episode, label or "Türkçe")
            out.append({
                "provider": NAME, "id": sid, "release": release,
                "releases": [release], "title": title, "year": q.year,
                "author": "AnimeKalesi", "fps": None, "hi": False,
                "machine": False, "pack": False, "season": season or 1,
                "episode": episode, "downloads": 0, "url": download_url,
                "page": page_url, "note": "Türkçe anime altyazısı · indirici endpoint'i test edilmeli",
            })
    return out


def download(http, item, cfg):
    del cfg
    url = (item.get("url") or "").strip()
    if not url:
        raise ProviderError("AnimeKalesi altyazı indirme bağlantısı yok")
    body = http.get(url, headers={"Referer": item.get("page") or BASE + "/"}).body
    if not body or body.lstrip().lower().startswith((b"<!doctype html", b"<html")):
        raise ProviderError("AnimeKalesi indirici dosya yerine HTML/modal yanıtı döndürdü")
    return body, "animekalesi-%s.srt" % (item.get("id") or "subtitle")
