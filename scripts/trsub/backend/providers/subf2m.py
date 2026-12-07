# -*- coding: utf-8 -*-
"""SubF2M — anahtarsız film/dizi altyazı arşivi; HTML scraper."""
import html
import re
import urllib.parse

from core import ProviderError, title_matches, episode_in_name

NAME = "subf2m"
LABEL = "SubF2M"
BASE = "https://subf2m.co"


def _clean(value):
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", value or ""))).strip()


def _absolute(url):
    return urllib.parse.urljoin(BASE + "/", html.unescape(url or ""))


def search(http, q, cfg):
    del cfg
    if not q.title:
        return []
    query = q.title
    if q.episode is not None and q.season is not None:
        query += " S%02dE%02d" % (q.season, q.episode)
    elif q.year:
        query += " %d" % q.year
    url = BASE + "/subtitles/searchbytitle?query=" + urllib.parse.quote(query, safe="") + "&l="
    body = http.get_text(url)
    links = re.findall(r'<a\b[^>]*href=["\'](/subtitles/[^"\']+)["\'][^>]*>(.*?)</a>', body or "", re.I | re.S)
    # Duplicate links occur in cards and sidebars; keep only plausible title pages.
    candidates, seen = [], set()
    for path, label in links:
        title = _clean(label)
        slug_title = re.sub(r"-season-\d+(?:-\d{4})?$", "", path.rsplit("/", 1)[-1]).replace("-", " ")
        display = title or slug_title
        if path in seen or not title_matches(q, display + " " + slug_title):
            continue
        seen.add(path)
        candidates.append((path, display))
        if len(candidates) >= 6:
            break
    out, seen_subs = [], set()
    for path, title in candidates:
        lang_url = _absolute(path.rstrip("/") + "/turkish")
        page = http.get_text(lang_url)
        # Subtitle releases are grouped in list items; each item's download link opens a detail page.
        blocks = re.split(r"<li\b[^>]*class=[\"'][^\"']*\bitem\b[^\"']*[\"'][^>]*>", page or "", flags=re.I)
        if len(blocks) == 1:
            blocks = re.findall(r"<li\b[^>]*>(.*?)</li>", page or "", re.I | re.S)
        for block in blocks:
            dl = re.search(r'<a\b(?=[^>]*class=["\'][^"\']*\bdownload\b)(?=[^>]*href=["\']([^"\']+)["\'])[^>]*>', block, re.I | re.S)
            if not dl:
                dl = re.search(r'<a\b[^>]*href=["\']([^"\']+)["\'][^>]*>\s*(?:Download|İndir)', block, re.I | re.S)
            if not dl:
                continue
            release_text = _clean(block)
            se, ep = episode_in_name(release_text)
            if q.episode is not None:
                if ep is not None and ep != q.episode:
                    continue
                if se is not None and q.season is not None and se != q.season:
                    continue
            href = _absolute(dl.group(1))
            sid = href.rstrip("/").rsplit("/", 1)[-1]
            if sid in seen_subs:
                continue
            seen_subs.add(sid)
            # Resolve the detail page now; SubF2M's actual file URL is normally a downloadButton href.
            detail = http.get_text(href, headers={"Referer": lang_url})
            button = re.search(r'<a\b(?=[^>]*id=["\']downloadButton["\'])(?=[^>]*href=["\']([^"\']+)["\'])[^>]*>', detail or "", re.I | re.S)
            download_url = _absolute(button.group(1)) if button else ""
            out.append({
                "provider": NAME, "id": sid, "release": release_text or title,
                "releases": [release_text] if release_text else [], "title": title,
                "year": q.year, "author": "", "fps": None, "hi": False,
                "machine": False, "pack": bool(re.search(r"complete|season", release_text, re.I)),
                "season": se, "episode": ep, "downloads": 0,
                "url": download_url, "page": href,
                "note": "SubF2M · indirme bağlantısı sayfada varsa",
            })
    return out


def download(http, item, cfg):
    del cfg
    url = (item.get("url") or "").strip()
    page = (item.get("page") or "").strip()
    if not url:
        raise ProviderError("SubF2M sayfasında doğrudan indirme bağlantısı bulunamadı")
    body = http.get(url, headers={"Referer": page}).body
    if not body or body.lstrip().lower().startswith((b"<!doctype html", b"<html")):
        raise ProviderError("SubF2M indirme yanıtı altyazı/arşiv dosyası değil")
    return body, "subf2m-%s.zip" % (item.get("id") or "subtitle")
