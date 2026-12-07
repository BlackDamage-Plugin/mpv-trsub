# -*- coding: utf-8 -*-
"""
Gestdown / Addic7ed (api.gestdown.info) — API anahtarı gerektirmeyen dizi altyazı kaynağı.
"""
import re
import urllib.parse

from core import ProviderError, title_matches

NAME = "gestdown"
LABEL = "Gestdown (Addic7ed)"
BASE = "https://api.gestdown.info"


def search(http, q, cfg):
    # Gestdown yalnızca bölüm numaralı diziler içindir.
    if q.episode is None or not (q.title or "").strip():
        return []

    show_url = "%s/shows/search/%s" % (BASE, urllib.parse.quote(q.title))
    data = http.get_json(show_url, headers={"Accept": "application/json"})
    shows = (data.get("shows") or []) if isinstance(data, dict) else []
    if not shows:
        return []

    picked = None
    q_low = q.title.strip().lower()
    for sh in shows:
        if not isinstance(sh, dict):
            continue
        name = (sh.get("name") or "").strip()
        if name.lower() == q_low:
            picked = sh
            break
    if not picked:
        for sh in shows:
            if not isinstance(sh, dict):
                continue
            if title_matches(q, sh.get("name") or ""):
                picked = sh
                break
    if not picked:
        return []

    show_id = picked.get("id")
    if not show_id:
        return []

    season = int(q.season if q.season is not None else 1)
    episode = int(q.episode)
    sub_url = "%s/subtitles/get/%s/%d/%d/Turkish" % (
        BASE, urllib.parse.quote(str(show_id)), season, episode
    )
    res = http.get_json(sub_url, headers={"Accept": "application/json"})
    if not isinstance(res, dict):
        return []

    ep_info = res.get("episode") or {}
    show_name = (ep_info.get("show") or picked.get("name") or q.title).strip()
    items = []
    for sub in res.get("matchingSubtitles") or []:
        if not isinstance(sub, dict):
            continue
        dl_uri = (sub.get("downloadUri") or "").strip()
        sid = str(sub.get("subtitleId") or dl_uri)
        if not dl_uri:
            continue
        ver = (sub.get("version") or sub.get("release") or "").strip()
        quals = " ".join(sub.get("qualities") or [])
        release = ver or ("%s S%02dE%02d %s" % (show_name, season, episode, quals)).strip()
        releases = [r.strip() for r in ver.split(",") if r.strip()] if ver else [release]
        dl_url = dl_uri if dl_uri.startswith("http") else (BASE + dl_uri)
        notes = []
        if sub.get("completed") is False:
            notes.append("eksik")
        if sub.get("corrected"):
            notes.append("düzeltilmiş")
        items.append({
            "provider": NAME,
            "id": sid,
            "release": release,
            "releases": releases,
            "filename": "%s.S%02dE%02d.tr.srt" % (re.sub(r"[^\w.-]+", ".", show_name), season, episode),
            "title": show_name,
            "year": q.year,
            "author": (sub.get("source") or "Addic7ed"),
            "fps": None,
            "hi": bool(sub.get("hearingImpaired")),
            "machine": False,
            "pack": False,
            "season": season,
            "episode": episode,
            "downloads": int(sub.get("downloadCount") or 0),
            "url": dl_url,
            "page": "https://www.addic7ed.com/",
            "note": " · ".join(notes),
        })
    return items


def download(http, item, cfg):
    url = (item.get("url") or "").strip()
    if not url:
        raise ProviderError("Gestdown indirme bağlantısı yok")
    data = http.get(url, headers={"Accept": "*/*"}).body
    if not data:
        raise ProviderError("Gestdown altyazı dosyası boş")
    fname = item.get("filename") or "gestdown.srt"
    return data, fname
