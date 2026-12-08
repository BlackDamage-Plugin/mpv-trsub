# -*- coding: utf-8 -*-
"""AnimeKalesi community GitHub archive: conservative exact episode matching."""
import re
import urllib.parse
from core import ProviderError, norm

NAME = 'animekalesi_archive'
LABEL = 'AnimeKalesi Arşiv'
REPO = 'https://api.github.com/repos/ewgsta/animekalesi'
TREE = REPO + '/git/trees/main?recursive=1'


def search(http, q, cfg):
    del cfg
    if not q.title or q.episode is None:
        return []
    data = http.get_json(TREE)
    if not isinstance(data, dict) or data.get('truncated') or not isinstance(data.get('tree'), list):
        raise ProviderError('Anime arşivi indeksi eksik veya geçersiz')
    entries = [x.get('path', '') for x in data['tree'] if isinstance(x, dict) and x.get('type') == 'blob']
    dirs = {p.split('/')[1] for p in entries if p.startswith('altyazilar/') and len(p.split('/')) == 3}
    wanted = norm(q.title)
    season = q.season
    if season and season > 1:
        wanted += ' ' + str(season)
    matches = []
    for d in dirs:
        name = norm(d)
        # Parenthesized release year may be omitted only if unambiguous.
        without_year = norm(re.sub(r'\s*\((?:19|20)\d{2}\)\s*$', '', d))
        if name == wanted or without_year == wanted:
            year = re.search(r'\(((?:19|20)\d{2})\)\s*$', d)
            if q.year and year and int(year.group(1)) != q.year:
                continue
            matches.append(d)
    if len(matches) != 1:
        return []
    directory = matches[0]
    out = []
    for path in sorted(entries):
        parts = path.split('/')
        if len(parts) != 3 or parts[0] != 'altyazilar' or parts[1] != directory:
            continue
        name = parts[2]
        m = re.fullmatch(re.escape(directory) + r'[- ](\d{1,4})\.(srt|ass|ssa)', name, re.I)
        if not m or int(m.group(1)) != q.episode:
            continue
        url = REPO + '/contents/' + urllib.parse.quote(path, safe='/') + '?ref=main'
        out.append({'provider': NAME, 'id': path, 'release': name, 'releases': [name],
                    'filename': name, 'title': directory, 'year': q.year, 'author': 'AnimeKalesi arşivi',
                    'fps': None, 'hi': False, 'machine': False, 'pack': False,
                    'season': season or 1, 'episode': q.episode, 'downloads': 0,
                    'url': url, 'page': 'https://github.com/ewgsta/animekalesi',
                    'note': 'Topluluk arşivi; sürüm ve senkron kontrolü gerekli'})
    return out


def download(http, item, cfg):
    del cfg
    path = str(item.get('id') or '')
    parts = path.split('/')
    if len(parts) != 3 or parts[0] != 'altyazilar' or any(p in ('', '.', '..') for p in parts) or not re.search(r'\.(?:ass|ssa|srt)$', parts[-1], re.I):
        raise ProviderError('Geçersiz arşiv dosya yolu')
    url = REPO + '/contents/' + urllib.parse.quote(path, safe='/') + '?ref=main'
    body = http.get(url, headers={'Accept': 'application/vnd.github.raw+json'}).body
    head = body.lstrip(b'\xef\xbb\xbf \r\n\t')
    if not head or head.startswith((b'version https://git-lfs.github.com/spec/', b'<!DOCTYPE', b'<html', b'{')):
        raise ProviderError('Arşiv gerçek altyazı yerine geçersiz içerik döndürdü')
    if not (b'-->' in body or b'Dialogue:' in body):
        raise ProviderError('Arşivde zamanlı altyazı bulunamadı')
    return body, parts[-1]
