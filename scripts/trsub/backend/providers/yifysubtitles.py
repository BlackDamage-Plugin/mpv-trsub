# -*- coding: utf-8 -*-
"""
YIFY Subtitles (yifysubtitles.ch) — API anahtarı gerektirmeyen Türkçe film altyazı kaynağı.
"""
import html as html_lib
import re

from core import ProviderError, resolve_imdb_id

NAME = "yifysubtitles"
LABEL = "YIFY Subtitles"
BASE = "https://yifysubtitles.ch"

_ROW_RE = re.compile(r'<tr\b[^>]*data-id="(\d+)"[^>]*>(.*?)</tr>', re.S | re.I)
_LANG_RE = re.compile(r'<span[^>]*class="[^"]*sub-lang[^"]*"[^>]*>(.*?)</span>', re.S | re.I)
_HREF_RE = re.compile(r'<a[^>]*href="(/subtitles/[^"]+)"[^>]*>(.*?)</a>', re.S | re.I)
_RATING_RE = re.compile(r'<td[^>]*class="[^"]*rating-cell[^"]*"[^>]*>.*?<span[^>]*>([-+]?\d+)</span>', re.S | re.I)
_UPLOADER_RE = re.compile(r'<td[^>]*class="[^"]*uploader-cell[^"]*"[^>]*>(.*?)</td>', re.S | re.I)
_ZIP_RE = re.compile(r'href="([^"]+\.zip)"', re.I)


def _strip_tags(s):
    return html_lib.unescape(re.sub(r"<[^>]+>", " ", s or "")).strip()


def search(http, q, cfg):
    # YIFY Subtitles yalnızca filmler içindir.
    if q.is_series or q.episode is not None:
        return []
    imdb_id = resolve_imdb_id(http, q, cfg)
    if not imdb_id:
        return []

    page_url = "%s/movie-imdb/%s" % (BASE, imdb_id)
    text = http.get_text(page_url, headers={"Accept": "text/html"})
    if not text:
        return []

    items = []
    seen = set()
    for row_id, body in _ROW_RE.findall(text):
        lm = _LANG_RE.search(body)
        if not lm:
            continue
        lang = _strip_tags(lm.group(1)).lower()
        if lang not in ("turkish", "tr", "türkçe"):
            continue

        hm = _HREF_RE.search(body)
        if not hm:
            continue
        rel_path = hm.group(1).strip()
        if rel_path in seen:
            continue
        seen.add(rel_path)

        raw_rel = re.sub(r"(?is)<span[^>]*text-muted[^>]*>.*?</span>", "", hm.group(2))
        release = re.sub(r"\s+", " ", _strip_tags(raw_rel)).strip() or q.title
        rm = _RATING_RE.search(body)
        rating = int(rm.group(1)) if rm else 0
        um = _UPLOADER_RE.search(body)
        author = re.sub(r"\s+", " ", _strip_tags(um.group(1))) if um else ""
        hi = "hi-subtitle" in body.lower()

        slug = rel_path.split("/subtitles/", 1)[-1].strip("/")
        zip_url = "%s/subtitle/%s.zip" % (BASE, slug)
        detail_url = BASE + rel_path

        items.append({
            "provider": NAME,
            "id": row_id,
            "release": release,
            "releases": [release],
            "filename": slug + ".zip",
            "title": q.title,
            "year": q.year,
            "author": author,
            "fps": None,
            "hi": hi,
            "machine": False,
            "pack": False,
            "season": None,
            "episode": None,
            "downloads": max(0, rating * 20),
            "url": zip_url,
            "page": detail_url,
            "note": ("puan %+d" % rating) if rating else "",
        })
    return items


def download(http, item, cfg):
    url = (item.get("url") or "").strip()
    page = (item.get("page") or BASE).strip()
    if not url:
        raise ProviderError("YIFY Subtitles indirme bağlantısı yok")
    try:
        data = http.get(url, headers={"Referer": page}).body
        if data and data[:2] == b"PK":
            return data, item.get("filename") or "yify.zip"
    except Exception:
        data = b""

    # Yedek: detay sayfasından gerçek .zip bağlantısını çek
    html_text = http.get_text(page, headers={"Accept": "text/html"})
    m = _ZIP_RE.search(html_text or "")
    if not m:
        raise ProviderError("YIFY Subtitles ZIP bağlantısı bulunamadı")
    dl_url = m.group(1)
    if dl_url.startswith("/"):
        dl_url = BASE + dl_url
    data = http.get(dl_url, headers={"Referer": page}).body
    if not data:
        raise ProviderError("YIFY Subtitles indirilen dosya boş")
    return data, item.get("filename") or "yify.zip"
