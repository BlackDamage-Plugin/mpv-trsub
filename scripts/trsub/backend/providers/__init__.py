# -*- coding: utf-8 -*-
"""
Sağlayıcı (site) kayıt defteri.

Her sağlayıcı modülünde şunlar bulunur:
    NAME   : kısa ad (trsub.conf'taki providers listesinde kullanılır)
    LABEL  : menüde görünen ad
    search(http, q, cfg)        -> [item, ...]
    download(http, item, cfg)   -> (bytes, dosya_adı)

item sözlüğü alanları:
    provider, id, release, releases[], title, author, fps, hi, machine, pack,
    season, episode, year, downloads, url (indirme), page (tarayıcı), note, browser_only
"""
from importlib import import_module

ALL = [
    "cache",
    "altyazidb",
    "altyazidb_api",
    "thesubtitledb",
    "opensubtitles",
    "turkcealtyazi",
    "yifysubtitles",
    "gestdown",
    "anisub",
    "anizium",
    "subdl",
    "subsource",
    "subtitlecat",
    "subf2m",
    "tvsubtitles",
    "animekalesi",
    "animekalesi_archive",
]

_loaded = {}


def get(name):
    name = (name or "").strip().lower()
    if name in _loaded:
        return _loaded[name]
    if name not in ALL:
        raise KeyError(name)
    mod = import_module("providers." + name)
    _loaded[name] = mod
    return mod


def labels():
    out = {}
    for n in ALL:
        try:
            out[n] = get(n).LABEL
        except Exception:
            out[n] = n
    return out
