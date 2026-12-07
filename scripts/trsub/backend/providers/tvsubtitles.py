# -*- coding: utf-8 -*-
"""TVsubtitles.net — anahtarsız dizi altyazısı arşivi."""
import html
import re
import urllib.parse

from core import ProviderError, title_matches, episode_in_name

NAME = "tvsubtitles"
LABEL = "TVsubtitles.net"
BASE = "https://www.tvsubtitles.net"


def _clean(value):
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", value or ""))).strip()


def search(http, q, cfg):
    if q.episode is None or not q.title:
        return []
    index = http.get_text(BASE + "/tvshows.html")
    shows = []
    for row in re.findall(r"<tr\b[^>]*>(.*?)</tr>", index or "", re.I | re.S):
        m = re.search(r'href=["\']/tvshow-(\d+)-(\d+)\.html["\'][^>]*>(.*?)</a>', row, re.I | re.S)
        if not m:
            continue
        title = _clean(m.group(3))
        if title_matches(q, title):
            exact = title.lower() == q.title.lower()
            shows.append((not exact, title, m.group(1)))
    if not shows:
        return []
    shows.sort()
    out, seen = [], set()
    for _rank, show, show_id in shows[:3]:
        season = int(q.season or 1)
        season_page = BASE + "/tvshow-%s-%d.html" % (show_id, season)
        page = http.get_text(season_page)
        for row in re.findall(r"<tr\b[^>]*>(.*?)</tr>", page or "", re.I | re.S):
            em = re.search(r"\b(\d+)\s*x\s*(\d+)\b", _clean(row), re.I)
            if not em or int(em.group(1)) != season or int(em.group(2)) != int(q.episode):
                continue
            for sub_id in re.findall(r'href=["\']/subtitle-(\d+)\.html["\'][^>]*>\s*(?:<img[^>]*flags/tr\.gif|<img[^>]*flags/tr\.png)', row, re.I):
                if sub_id in seen:
                    continue
                seen.add(sub_id)
                detail = BASE + "/subtitle-%s.html" % sub_id
                detail_page = http.get_text(detail)
                release = _clean(re.search(r"<h1[^>]*>(.*?)</h1>", detail_page or "", re.I | re.S).group(1)) if re.search(r"<h1[^>]*>(.*?)</h1>", detail_page or "", re.I | re.S) else "%s S%02dE%02d" % (show, season, int(q.episode))
                rip = re.search(r"<b>rip:</b>\s*(.*?)<", detail_page or "", re.I | re.S)
                if rip:
                    release += " " + _clean(rip.group(1))
                out.append({
                    "provider": NAME, "id": sub_id, "release": release,
                    "releases": [release], "title": show, "year": q.year,
                    "author": "", "fps": None, "hi": False, "machine": False,
                    "pack": False, "season": season, "episode": int(q.episode),
                    "downloads": 0, "url": detail, "page": detail,
                    "note": "TVsubtitles.net",
                })
    return out


def download(http, item, cfg):
    del cfg
    page = item.get("page") or item.get("url") or ""
    sid = str(item.get("id") or "")
    if not sid:
        raise ProviderError("TVsubtitles subtitle ID eksik")
    dl_page = BASE + "/download-%s.html" % urllib.parse.quote(sid, safe="")
    body = http.get(dl_page, headers={"Referer": page}).body
    # Site kısa bekleme sayfası ve ardından JS ile birleştirilen arşiv yolunu döndürüyor.
    text = body.decode("utf-8", "replace")
    parts = sorted((int(n), v) for n, v in re.findall(r"var\s+s(\d+)\s*=\s*['\"]([^'\"]+)['\"]", text, re.I))
    if parts:
        rel = "".join(v for _, v in parts).lstrip("/")
        body = http.get(urllib.parse.urljoin(BASE + "/", rel), headers={"Referer": dl_page}).body
    if not body or body.lstrip().lower().startswith((b"<!doctype html", b"<html")):
        raise ProviderError("TVsubtitles indirme yanıtı arşiv değil (site bekleme/koruma sayfası döndürdü)")
    return body, "tvsubtitles-%s.zip" % sid
