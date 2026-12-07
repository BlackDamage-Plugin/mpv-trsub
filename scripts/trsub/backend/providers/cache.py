# -*- coding: utf-8 -*-
"""
Yerel paket önbelleği.

Bir dizi/anime için sezon paketi (zip/rar içinde çok bölüm) indirildiğinde, paketteki
tüm bölümler trsub_cache/packs/<id>/ altına açılır. Sonraki bölümler oynatılırken
önce burada aranır — siteye tekrar gitmeden anında yüklenir.
"""
import json
import os
import re

from core import norm, tokens, episode_in_name, title_matches, SUB_EXTS, log

NAME = "cache"
LABEL = "Yerel paket önbelleği"


def packs_dir(cfg):
    d = cfg.get("_cache_dir") or ""
    return os.path.join(d, "packs") if d else ""


def search(http, q, cfg):
    root = packs_dir(cfg)
    if not root or not os.path.isdir(root):
        return []
    items = []
    for pid in sorted(os.listdir(root)):
        pdir = os.path.join(root, pid)
        if not os.path.isdir(pdir):
            continue
        meta = {}
        mp = os.path.join(pdir, "meta.json")
        try:
            with open(mp, "r", encoding="utf-8") as f:
                meta = json.load(f)
        except Exception:
            pass
        ptitle = meta.get("title") or pid
        if not (title_matches(q, ptitle) or title_matches(q, pid)):
            continue
        for fn in sorted(os.listdir(pdir)):
            if os.path.splitext(fn)[1].lower() not in SUB_EXTS:
                continue
            se, ep = episode_in_name(fn, allow_bare=True)
            if q.episode is not None:
                if ep != q.episode:
                    continue
                if se is not None and q.season is not None and se != q.season:
                    continue
                if se is None and meta.get("season") is not None and q.season is not None and int(meta["season"]) != q.season:
                    continue
            else:
                if ep is not None:
                    continue
            items.append({
                "provider": NAME,
                "id": os.path.join(pid, fn),
                "release": fn,
                "releases": [],
                "title": ptitle,
                "year": None,
                "author": meta.get("provider_label") or meta.get("provider") or "",
                "fps": None,
                "hi": False,
                "machine": False,
                "pack": False,
                "season": se if se is not None else meta.get("season"),
                "episode": ep,
                "downloads": 0,
                "url": os.path.join(pdir, fn),
                "page": "",
                "note": "önbellek · " + (meta.get("source_release") or pid)[:50],
            })
    return items


def download(http, item, cfg):
    with open(item["url"], "rb") as f:
        return f.read(), os.path.basename(item["url"])
