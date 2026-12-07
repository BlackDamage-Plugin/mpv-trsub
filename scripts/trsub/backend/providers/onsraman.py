# -*- coding: utf-8 -*-
"""
Onsraman — bağımsız çevirmen (onsraman.wordpress.com). Yeni filmlerin BluRay / WEB / REMUX
sürümlerine ayrı ayrı senkronlanmış Türkçe çeviriler yayınlar; dosyalar OneDrive'da (.rar).

WordPress.com'un herkese açık REST API'si ile aranır, OneDrive paylaşım linki
api.onedrive.com üzerinden doğrudan indirmeye çevrilir.
"""
import re
import urllib.parse
import xml.etree.ElementTree as ET

from core import (ProviderError, HttpError, strip_tags, html_unescape, norm, tokens, title_matches,
                  onedrive_direct, YEAR_RE, to_int, log)

NAME = "onsraman"
LABEL = "Onsraman"
SITE = "onsraman.wordpress.com"
API = "https://public-api.wordpress.com/rest/v1.1/sites/%s/posts/" % SITE

LINK_RE = re.compile(r'https?://(?:1drv\.ms|onedrive\.live\.com)/[^\s"\'<>)\]]+', re.I)
EXT_RE = re.compile(r"\.(?:rar|zip|srt|7z)\b", re.I)
TOKEN_CHARS = set("ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789.-_[]()+&,'")


def _label_before(text):
    """Metindeki son '.rar/.zip' dosya adını (boşluksuz token) döndür."""
    last = None
    for m in EXT_RE.finditer(text):
        last = m
    if not last:
        return ""
    i, end = last.start(), last.end()
    while i > 0 and text[i - 1] in TOKEN_CHARS:
        i -= 1
    return text[i:end].strip(".-_(),")


def _rss_posts(http, q):
    """Public WordPress RSS fallback if the public REST API is blocked/rate-limited."""
    url = "https://%s/?%s" % (SITE, urllib.parse.urlencode({"s": q.title, "feed": "rss2"}))
    response = http.get(url, headers={"Accept": "application/rss+xml,application/xml,text/xml,*/*"})
    try:
        root = ET.fromstring(response.body)
    except ET.ParseError:
        raise ProviderError("Onsraman RSS: sunucu geçerli XML döndürmedi") from None
    posts = []
    for node in root.iter():
        if node.tag.rsplit("}", 1)[-1].lower() != "item":
            continue
        fields = {}
        for child in node:
            fields[child.tag.rsplit("}", 1)[-1].lower()] = child.text or ""
        title = html_unescape(fields.get("title", "")).strip()
        link = fields.get("link", "").strip()
        if title and link:
            posts.append({"title": title, "URL": link, "date": fields.get("pubdate", ""),
                          "content": fields.get("encoded") or fields.get("description") or ""})
    if not posts:
        raise ProviderError("Onsraman RSS: arama yanıtında yazı bulunamadı")
    return posts


def search(http, q, cfg):
    if not q.title:
        return []
    params = {"search": q.title, "number": 10, "fields": "title,URL,date,content"}
    try:
        data = http.get_json(API + "?" + urllib.parse.urlencode(params), headers={"Accept": "application/json"})
        posts = data.get("posts") or []
    except HttpError as e:
        if e.code not in (403, 429, 503):
            raise
        try:
            posts = _rss_posts(http, q)
        except ProviderError as rss_error:
            raise ProviderError("WordPress REST API HTTP %s; RSS yedeği de çalışmadı: %s — tarayıcıda aç: https://%s/?s=%s"
                                % (e.code, rss_error, SITE, urllib.parse.quote_plus(q.title))) from None
    items = []
    for post in posts:
        title = html_unescape(post.get("title") or "")
        if not title_matches(q, title):
            continue
        ym = YEAR_RE.search(title)
        pyear = to_int(ym.group(1)) if ym else None
        if q.year and pyear and abs(pyear - q.year) > 1:
            continue
        content = post.get("content") or ""
        # içerikte <a href="1drv.ms/..."> linkleri ve çevresindeki dosya adları
        text_pos = []
        for m in LINK_RE.finditer(content):
            url = html_unescape(m.group(0)).rstrip(".,;")
            text_pos.append((m.start(), url))
        seen = set()
        for pos, url in text_pos:
            if url in seen:
                continue
            seen.add(url)
            before = strip_tags(content[max(0, pos - 900):pos])
            label = _label_before(before)
            if not label:
                # link metni
                am = re.search(r'<a[^>]+href="%s"[^>]*>(.*?)</a>' % re.escape(url), content, re.S)
                label = strip_tags(am.group(1)) if am else ""
            if not label or norm(label) in ("indir", "download", "link", "onedrive"):
                label = title
            rel = re.sub(r"\.(rar|zip|srt|7z)$", "", label, flags=re.I)
            items.append({
                "provider": NAME,
                "id": url,
                "release": rel,
                "releases": [],
                "title": title,
                "year": pyear,
                "author": "Onsraman",
                "fps": None,
                "hi": False,
                "machine": False,
                "pack": False,
                "season": None,
                "episode": None,
                "downloads": 0,
                "url": url,
                "page": post.get("URL") or ("https://" + SITE),
                "note": (post.get("date") or "")[:10],
            })
        if not text_pos:
            # link bulunamadı ama yazı var → tarayıcıda aç
            items.append({
                "provider": NAME, "id": post.get("URL"), "release": title, "title": title, "year": pyear,
                "url": post.get("URL"), "page": post.get("URL"), "browser_only": True, "note": "yazıyı aç",
                "author": "Onsraman",
            })
    return items


def download(http, item, cfg):
    url = item["url"]
    direct = onedrive_direct(url)
    try:
        r = http.get(direct, headers={"Accept": "*/*"})
    except ProviderError as e:
        raise ProviderError("OneDrive indirme başarısız (%s) — sayfayı tarayıcıda açıp indir" % e)
    body = r.body
    if not body or b"<html" in body[:500].lower():
        raise ProviderError("OneDrive dosya yerine sayfa döndü — tarayıcıda aç")
    name = r.filename or "onsraman.rar"
    return body, name
