# -*- coding: utf-8 -*-
"""
AltyaziDB (altyazidb.online) — API anahtarı gerektirmeyen Stremio uyumlu Türkçe altyazı kaynağı.
Film, dizi ve anime (sezon paketinden sunucu tarafında doğru bölümü çıkarma dahil) destekler.
"""
import base64
import json
import re
import urllib.parse

from core import (ProviderError, HttpError, resolve_imdb_id, stremio_id_for,
                  episode_in_name, to_float, log)

NAME = "altyazidb"
LABEL = "AltyaziDB"
BASE = "https://altyazidb.online"


def _is_tr(lang):
    low = (lang or "").strip().lower()
    return (not low) or low in ("tr", "tur", "turkish", "tr-tr", "türkçe", "turkce")


def _encode_seg(s):
    return urllib.parse.quote(str(s), safe="")


def _filename_from_url(url):
    try:
        seg = url.rstrip("/").split("/")[-1].split(".")[0]
        pad = "=" * (-len(seg) % 4)
        obj = json.loads(base64.urlsafe_b64decode((seg + pad).encode("ascii")).decode("utf-8", "ignore"))
        return (obj.get("filename") or "").strip()
    except Exception:
        return ""


def search(http, q, cfg):
    imdb_id = resolve_imdb_id(http, q, cfg)
    if not imdb_id:
        return []
    stype, sid = stremio_id_for(imdb_id, q)
    enc_sid = ":".join(_encode_seg(p) for p in sid.split(":"))

    u = "%s/subtitles/%s/%s.json" % (BASE, stype, enc_sid)
    data = http.get_json(u, headers={"Accept": "application/json"})
    if not data:
        return []

    items = []
    seen = set()
    for sub in data.get("subtitles") or []:
        url = (sub.get("url") or "").strip()
        if not url or not _is_tr(sub.get("lang")):
            continue
        sid_item = str(sub.get("id") or url)
        if sid_item in seen:
            continue
        seen.add(sid_item)

        label = (sub.get("label") or sub.get("title") or sub.get("releaseInfo")
                 or sub.get("subtitleFileName") or q.title).strip()
        se, ep = episode_in_name(label)
        # Yanlış bölümü ele
        if q.episode is not None:
            if ep is not None and ep != q.episode:
                continue
            if se is not None and q.season is not None and se != q.season:
                continue
            # Sunucu zaten istenen bölümü (extract_ep) dönüyor
            if ep is None:
                ep = q.episode
            if se is None and q.season is not None:
                se = q.season

        # Etiket parçalarından çevirmen/fps ipucu çıkar (örn. "Onsraman • AMZN/WEB-DL 1080p • ...")
        parts = [p.strip() for p in label.split("•") if p.strip()]
        author = ""
        fps = None
        is_pack_src = any(p.lower() == "paket" for p in parts)
        for p in parts:
            if re.match(r"(?i)^S\d+E\d+$", p) or p.lower() == "paket":
                continue
            if re.fullmatch(r"(23\.976|23\.98|24(\.0+)?|25(\.0+)?|29\.97|30(\.0+)?)(\s*fps)?", p, re.I):
                fps = to_float(re.sub(r"(?i)fps", "", p))
                continue
            if re.fullmatch(r"\d+(\.\d+)?", p):
                continue
            if re.search(r"(?i)(web-?dl|webrip|bluray|bdrip|remux|hdtv|dvd-?rip|1080p|2160p|720p|480p|4k|x264|x265|hevc|amzn|atvp|nf|dsnp|\bweb\b)", p):
                continue
            if len(parts) >= 2 and not author and len(p) <= 24:
                author = p

        if fps is None:
            fm = re.search(r"\b(23\.976|23\.98|24\.000|25\.000|29\.97|24|25)\s*fps\b", label, re.I)
            if fm:
                fps = to_float(fm.group(1))

        fname = (sub.get("subtitleFileName") or _filename_from_url(url) or "").strip()
        items.append({
            "provider": NAME,
            "id": sid_item,
            "release": label,
            "releases": [fname] if fname else [],
            "filename": fname,
            "title": q.title,
            "year": q.year,
            "author": author,
            "fps": fps,
            "hi": bool(re.search(r"(?i)\b(hi|sdh)\b", label)),
            "machine": bool(re.search(r"(?i)\b(ai|makine|machine)\b", label)),
            "pack": False,  # AltyaziDB sunucu tarafında tek bölüm çıkarır (extract_ep)
            "season": se,
            "episode": ep,
            "downloads": 0,
            "url": url,
            "page": BASE,
            "note": "Paket→bölüm" if is_pack_src else "",
        })
    return items


def download(http, item, cfg):
    url = item.get("url") or ""
    if not url:
        raise ProviderError("AltyaziDB: indirme adresi yok")
    r = http.get(url, headers={"Accept": "*/*"})
    body = r.body
    if not body or b"<html" in body[:400].lower():
        raise ProviderError("AltyaziDB: altyazı yerine hata sayfası döndü")
    fname = r.filename or "altyazidb.srt"
    head = body[:300].decode("utf-8", "ignore").lstrip()
    if head.startswith("[Script Info]") or "[V4+ Styles]" in head:
        fname = re.sub(r"\.[^.]+$", ".ass", fname) if "." in fname else fname + ".ass"
    return body, fname
