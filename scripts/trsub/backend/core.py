# -*- coding: utf-8 -*-
"""
trsub backend — ortak yardımcılar.

Sadece Python standart kütüphanesi kullanılır (pip gerektirmez).
  - Http          : urllib tabanlı, cookie + gzip + proxy destekli istemci
  - parse_media   : dosya adından başlık / yıl / sezon / bölüm / kaynak çıkarır (guessit-lite)
  - score_item    : bir altyazı sonucunun, oynatılan dosyaya ne kadar uyduğunu puanlar
  - extract_*     : zip / rar / 7z arşivlerini açar, içinden doğru altyazıyı seçer
  - write_subtitle: altyazıyı UTF-8 olarak videonun yanına kaydeder
"""
import io
import json
import math
import os
import re
import shutil
import ssl
import struct
import subprocess
import sys
import tempfile
import zipfile
import gzip
import zlib
import http.client
import socket
import time
import http.cookiejar
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass, field, asdict

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36")

SUB_EXTS = (".srt", ".ass", ".ssa", ".vtt", ".sub")
ARCHIVE_EXTS = (".zip", ".rar", ".7z")

IS_WINDOWS = sys.platform.startswith("win")

# Known resolver IPs let DoH bootstrap even when the configured/system DNS is blocked.
DOH_BOOTSTRAP = {
    "cloudflare": ("cloudflare-dns.com", ("1.1.1.1", "1.0.0.1"), "/dns-query"),
    "google": ("dns.google", ("8.8.8.8", "8.8.4.4"), "/resolve"),
}


# --------------------------------------------------------------------------
# Hatalar
# --------------------------------------------------------------------------
class ProviderError(Exception):
    """Kullanıcıya gösterilecek, anlaşılır hata."""


class SkipProvider(Exception):
    """Sağlayıcı bu istek için atlandı (örn. API anahtarı yok)."""


def log(*a):
    """stderr'e yaz — Lua tarafı bunu trsub.log'a ekler."""
    try:
        print(" ".join(str(x) for x in a), file=sys.stderr, flush=True)
    except Exception:
        pass


# --------------------------------------------------------------------------
# HTTP
# --------------------------------------------------------------------------
class Response:
    def __init__(self, status, url, headers, body):
        self.status = status
        self.url = url
        self.headers = headers
        self.body = body

    @property
    def text(self):
        return decode_html(self.body, self.headers.get("Content-Type", "") if self.headers else "")

    def json(self):
        return json.loads(self.text)

    @property
    def filename(self):
        """Content-Disposition'dan dosya adı."""
        cd = self.headers.get("Content-Disposition", "") if self.headers else ""
        m = re.search(r"filename\*?=(?:UTF-8'')?\"?([^\";]+)", cd, re.I)
        if m:
            return urllib.parse.unquote(m.group(1).strip())
        path = urllib.parse.urlparse(self.url).path
        return urllib.parse.unquote(os.path.basename(path)) or "download"


def decode_html(body, content_type=""):
    if not body:
        return ""
    m = re.search(r"charset=([\w\-]+)", content_type or "", re.I)
    cs = m.group(1).lower() if m else None
    if not cs:
        head = body[:4096].decode("ascii", "ignore")
        m = re.search(r"charset=[\"']?([\w\-]+)", head, re.I)
        cs = m.group(1).lower() if m else None
    for enc in [cs, "utf-8", "cp1254", "latin-1"]:
        if not enc:
            continue
        try:
            if enc in ("iso-8859-9", "windows-1254"):
                enc = "cp1254"
            return body.decode(enc)
        except Exception:
            continue
    return body.decode("utf-8", "replace")


class _DoHHTTPSConnection(http.client.HTTPSConnection):
    """HTTPS connection that resolves the destination through DoH, retaining TLS SNI/Host."""

    def __init__(self, *args, doh_resolver=None, **kwargs):
        self._doh_resolver = doh_resolver
        super().__init__(*args, **kwargs)
        self._create_connection = self._create_with_doh

    def _create_with_doh(self, address, timeout=socket._GLOBAL_DEFAULT_TIMEOUT, source_address=None):
        host, port = address
        if self._doh_resolver:
            try:
                for ip in self._doh_resolver(host):
                    try:
                        return socket.create_connection((ip, port), timeout, source_address)
                    except OSError:
                        continue
            except Exception:
                pass
        return socket.create_connection(address, timeout, source_address)


class _DoHHTTPSHandler(urllib.request.HTTPSHandler):
    def __init__(self, context, resolver):
        super().__init__(context=context)
        self._resolver = resolver

    def https_open(self, req):
        resolver = self._resolver

        def connection(host, **kwargs):
            return _DoHHTTPSConnection(host, doh_resolver=resolver, **kwargs)

        return self.do_open(connection, req, context=self._context,
                            check_hostname=self._context.check_hostname)


class Http:
    def __init__(self, cfg=None):
        cfg = cfg or {}
        self.cj = http.cookiejar.CookieJar()
        self._doh_mode = str(cfg.get("dns_over_https", "cloudflare") or "cloudflare").strip().lower()
        self._doh_cache = {}
        handlers = [urllib.request.HTTPCookieProcessor(self.cj)]
        proxy = (cfg.get("proxy") or "").strip()
        if proxy:
            handlers.append(urllib.request.ProxyHandler({"http": proxy, "https": proxy}))
        ctx = ssl.create_default_context()
        if str(cfg.get("insecure_ssl", "")).lower() in ("yes", "true", "1"):
            ctx.check_hostname = False
            ctx.verify_mode = ssl.CERT_NONE
        if self._doh_mode in ("cloudflare", "google"):
            handlers.append(_DoHHTTPSHandler(ctx, self._resolve_doh))
        else:
            handlers.append(urllib.request.HTTPSHandler(context=ctx))
        self.opener = urllib.request.build_opener(*handlers)
        try:
            self.timeout = float(cfg.get("http_timeout") or 15)
        except Exception:
            self.timeout = 15.0

    def _resolve_doh(self, host):
        """Resolve a hostname over HTTPS; cache answers briefly and never change OS DNS."""
        host = str(host or "").strip().rstrip(".")
        if not host or host.lower() == "localhost":
            return []
        try:
            import ipaddress
            ipaddress.ip_address(host)
            return []
        except ValueError:
            pass
        cached = self._doh_cache.get(host)
        now = time.monotonic()
        if cached and cached[0] > now:
            return list(cached[1])
        endpoint = DOH_BOOTSTRAP.get(self._doh_mode)
        if not endpoint:
            return []
        doh_host, bootstrap_ips, doh_path = endpoint
        query = urllib.parse.urlencode({"name": host, "type": "A"})
        request_path = doh_path + "?" + query
        conn = None
        try:
            # Keep hostname for TLS SNI/certificate verification and HTTP Host, but
            # open the TCP socket to the resolver's published IP (no OS DNS lookup).
            conn = http.client.HTTPSConnection(
                doh_host, timeout=min(self.timeout, 6), context=ssl.create_default_context())

            def connect_bootstrap(address, timeout=socket._GLOBAL_DEFAULT_TIMEOUT, source_address=None):
                last_error = None
                for ip in bootstrap_ips:
                    try:
                        return socket.create_connection((ip, address[1]), timeout, source_address)
                    except OSError as exc:
                        last_error = exc
                if last_error:
                    raise last_error
                raise OSError("DoH resolver bootstrap failed")

            conn._create_connection = connect_bootstrap
            conn.request("GET", request_path, headers={
                "Accept": "application/dns-json", "User-Agent": UA,
            })
            response = conn.getresponse()
            if response.status < 200 or response.status >= 300:
                raise OSError("DoH endpoint returned HTTP %s" % response.status)
            payload = json.loads(response.read().decode("utf-8"))
            answers = payload.get("Answer") or []
            ips = [a.get("data") for a in answers if a.get("type") in (1, 28) and a.get("data")]
            ttl = min([int(a.get("TTL") or 60) for a in answers] or [60])
            if ips:
                self._doh_cache[host] = (now + max(10, min(ttl, 600)), ips)
            else:
                self._doh_cache[host] = (now + 30, [])
            return ips
        except Exception:
            self._doh_cache[host] = (time.monotonic() + 15, [])
            return []
        finally:
            if conn is not None:
                try:
                    conn.close()
                except Exception:
                    pass

    def request(self, url, data=None, headers=None, method=None, timeout=None, referer=None):
        h = {
            "User-Agent": UA,
            "Accept": "*/*",
            "Accept-Language": "tr-TR,tr;q=0.9,en-US;q=0.8,en;q=0.7",
            "Accept-Encoding": "gzip, deflate",
        }
        if referer:
            h["Referer"] = referer
        if headers:
            h.update(headers)
        if isinstance(data, dict):
            data = urllib.parse.urlencode(data).encode("utf-8")
            h.setdefault("Content-Type", "application/x-www-form-urlencoded")
        elif isinstance(data, str):
            data = data.encode("utf-8")
        req = urllib.request.Request(url, data=data, headers=h, method=method)
        try:
            resp = self.opener.open(req, timeout=timeout or self.timeout)
        except urllib.error.HTTPError as e:
            body = b""
            try:
                body = e.read()
            except Exception:
                pass
            raise HttpError(e.code, url, body, e.headers) from None
        except urllib.error.URLError as e:
            raise ProviderError(friendly_url_error(e, url)) from None
        except (TimeoutError, OSError) as e:
            if "timed out" in str(e).lower():
                raise ProviderError("zaman aşımı (site yanıt vermedi)") from None
            raise ProviderError(friendly_url_error(e, url)) from None
        body = resp.read()
        enc = (resp.headers.get("Content-Encoding") or "").lower()
        try:
            if "gzip" in enc:
                body = gzip.decompress(body)
            elif "deflate" in enc:
                try:
                    body = zlib.decompress(body)
                except zlib.error:
                    body = zlib.decompress(body, -zlib.MAX_WBITS)
        except Exception:
            pass
        return Response(resp.status, resp.geturl(), resp.headers, body)

    def get(self, url, **kw):
        return self.request(url, **kw)

    def post(self, url, data, **kw):
        return self.request(url, data=data, method="POST", **kw)

    def get_text(self, url, **kw):
        return self.get(url, **kw).text

    def get_json(self, url, **kw):
        r = self.get(url, **kw)
        try:
            return r.json()
        except Exception:
            raise ProviderError("beklenmeyen yanıt (JSON değil) — site yapısı değişmiş veya engel sayfası dönmüş olabilir")


class HttpError(ProviderError):
    def __init__(self, code, url, body=b"", headers=None):
        self.code = code
        self.url = url
        self.body = body or b""
        self.headers = headers
        host = urllib.parse.urlparse(url).netloc
        low = self.body[:3000].decode("utf-8", "ignore").lower()
        if code in (403, 503) and ("cloudflare" in low or "just a moment" in low or "cf-" in low):
            msg = "Cloudflare doğrulaması (%s) — tarayıcıda açmak gerekebilir" % code
        elif code in (403, 503) and ("checking your browser" in low or "hashcash_config" in low or "/__challenge/" in low):
            msg = "tarayıcı doğrulaması (%s) — site bot koruması istiyor" % code
        elif code == 401:
            msg = "yetki hatası (401) — API anahtarı / kullanıcı bilgisi kontrol et"
        elif code == 403:
            msg = "erişim reddedildi (403)"
        elif code == 404:
            msg = "bulunamadı (404)"
        elif code == 429:
            msg = "çok fazla istek (429) — biraz bekle"
        else:
            msg = "HTTP %s" % code
        super().__init__("%s: %s" % (host, msg))


def friendly_url_error(e, url=""):
    host = urllib.parse.urlparse(url).netloc or url
    s = str(getattr(e, "reason", e)).lower()
    if "getaddrinfo" in s or "name or service not known" in s or "nodename" in s or "11001" in s:
        return ("%s: DNS çözülemedi — site erişime engelli olabilir (BTK). "
                "DNS'i 1.1.1.1 / 8.8.8.8 yap veya trsub.conf içinde proxy ayarla" % host)
    if "certificate" in s or "ssl" in s:
        return "%s: SSL hatası (%s)" % (host, s[:80])
    if "timed out" in s or "timeout" in s:
        return "%s: zaman aşımı" % host
    if "refused" in s or "10061" in s:
        return "%s: bağlantı reddedildi" % host
    if "reset" in s or "10054" in s:
        return "%s: bağlantı koptu (engelleme olabilir)" % host
    return "%s: bağlantı hatası (%s)" % (host, s[:100])


def is_cloudflare_challenge(html):
    low = (html or "")[:5000].lower()
    return (("just a moment" in low and "cloudflare" in low)
            or "cf-chl" in low
            or "challenge-platform" in low
            or ("checking your browser" in low and ("hashcash" in low or "/__challenge/" in low)))


# --------------------------------------------------------------------------
# Küçük yardımcılar
# --------------------------------------------------------------------------
def strip_tags(html):
    html = re.sub(r"<script.*?</script>|<style.*?</style>", " ", html or "", flags=re.S | re.I)
    html = re.sub(r"<br\s*/?>", " ", html, flags=re.I)
    html = re.sub(r"<[^>]+>", " ", html)
    html = html_unescape(html)
    return re.sub(r"\s+", " ", html).strip()


def html_unescape(s):
    import html as _h
    try:
        return _h.unescape(s or "")
    except Exception:
        return s or ""


def norm(s):
    """Karşılaştırma için normalize: küçük harf, Türkçe karakterleri sadeleştir, alfasayısal dışını boşluk yap."""
    s = (s or "").lower()
    tr = str.maketrans("çğıöşüâîû", "cgiosuaiu")
    s = s.translate(tr)
    s = re.sub(r"[^a-z0-9]+", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def tokens(s):
    return [t for t in norm(s).split() if t]


def to_int(x, default=None):
    try:
        return int(str(x).strip())
    except Exception:
        return default


def to_float(x, default=None):
    try:
        return float(str(x).strip().replace(",", "."))
    except Exception:
        return default


def _hms(text):
    """'01:45:03' / '1:45:03.500' / '105' → saniye (float) veya None."""
    if text is None:
        return None
    t = str(text).strip()
    if not t:
        return None
    if ":" not in t:
        return to_float(t)
    parts = t.split(":")
    try:
        parts = [float(x.replace(",", ".")) for x in parts]
    except ValueError:
        return None
    sec = 0.0
    for p in parts:
        sec = sec * 60 + p
    return sec if sec > 0 else None


def safe_name(s, maxlen=80):
    s = re.sub(r"[\\/:*?\"<>|\r\n\t]+", "_", s or "").strip(" .")
    return (s or "sub")[:maxlen]


def b64url_onedrive(url):
    import base64
    b = base64.b64encode(url.encode("utf-8")).decode("ascii")
    return "u!" + b.rstrip("=").replace("/", "_").replace("+", "-")


def onedrive_direct(url):
    """1drv.ms / onedrive.live.com paylaşım linkini doğrudan indirme URL'sine çevirir."""
    return "https://api.onedrive.com/v1.0/shares/%s/root/content" % b64url_onedrive(url)


# --------------------------------------------------------------------------
# Dosya adı çözümleme (guessit-lite)
# --------------------------------------------------------------------------
@dataclass
class Query:
    title: str = ""
    year: int = None
    season: int = None
    episode: int = None
    episode_end: int = None
    is_series: bool = False
    is_anime: bool = False
    release: str = ""
    source: str = ""        # bluray / web / hdtv / dvd / cam / ""
    source_raw: str = ""
    resolution: str = ""
    codec: str = ""
    group: str = ""
    fps: float = None
    duration: float = None    # mpv'nin bildirdiği video süresi (sn)
    filesize: int = 0
    moviehash: str = ""
    path: str = ""
    filename: str = ""
    dirname: str = ""
    is_url: bool = False
    title_override: str = ""
    imdb_id: str = ""
    tokens: list = field(default_factory=list)   # release'e özgü token'lar (başlık hariç)

    def to_dict(self):
        return asdict(self)

    @property
    def display(self):
        s = self.title or self.filename
        if self.episode is not None:
            if self.season is not None:
                s += " S%02dE%02d" % (self.season, self.episode)
            else:
                s += " - %02d" % self.episode
        elif self.year:
            s += " (%d)" % self.year
        return s


YEAR_RE = re.compile(r"(?<![\d])(19[2-9]\d|20[0-4]\d)(?![\d])")
SE_RES = [
    re.compile(r"(?i)(?<![a-z0-9])S(\d{1,2})[ ._-]*E(\d{1,3})(?:[ ._-]*E(\d{1,3}))?(?![0-9])"),
    re.compile(r"(?i)(?<![a-z0-9])(\d{1,2})x(\d{2,3})(?![0-9])"),
    re.compile(r"(?i)\bSeason[ ._-]*(\d{1,2})[ ._-]*(?:Episode|Ep)[ ._-]*(\d{1,3})\b"),
    re.compile(r"(?i)\bSezon[ ._-]*(\d{1,2})[ ._-]*B[oö]l[uü]m[ ._-]*(\d{1,3})\b"),
]
EP_ONLY_RES = [
    re.compile(r"(?i)(?<![a-z0-9])(?:Episode|Ep|B[oö]l[uü]m)[ ._-]*(\d{1,3})(?![0-9])"),
    re.compile(r"(?i)(?<![a-z0-9])E(\d{2,3})(?![0-9a-z])"),
]
SEASON_ONLY_RES = [
    re.compile(r"(?i)(?<![a-z0-9])S(\d{1,2})(?![0-9a-z])"),
    re.compile(r"(?i)\b(\d{1,2})(?:st|nd|rd|th)[ ._-]*Season\b"),
    re.compile(r"(?i)\bSeason[ ._-]*(\d{1,2})\b"),
    re.compile(r"(?i)\bPart[ ._-]*(\d{1,2})\b"),
    re.compile(r"(?i)\bSezon[ ._-]*(\d{1,2})\b"),
]
ANIME_RE = re.compile(
    r"^\s*(?:\[(?P<group>[^\]]+)\]\s*)?(?P<title>.+?)\s+-\s+(?P<ep>\d{1,4})(?:\.\d)?(?:v\d)?"
    r"(?:\s*(?:END|FIN|FINAL|OVA|ONA))?\s*(?P<rest>[\[(].*)?$", re.I)

# Başlık sınırı sayılan kalite etiketleri (başlıktan sonra gelirler)
BOUNDARY_RE = re.compile(
    r"(?i)(?<![a-z0-9])(2160p|1080p|1080i|720p|576p|480p|4k|uhd|blu-?ray|bdrip|brrip|bd-?remux|remux|"
    r"web-?dl|web-?rip|webrip|hdtv|pdtv|dvdrip|dvd-?r|dvdscr|hdrip|hdcam|camrip|telesync|hdts|"
    r"x264|x265|h[ .]?264|h[ .]?265|hevc|avc|av1|xvid|divx|10bit|hdr10\+?|hdr|"
    r"proper|repack|extended|unrated|remastered|imax|multi|dual[ .]?audio|dublaj|t[uü]rk[cç]e)(?![a-z0-9])")

ANIME_GROUPS = {
    "subsplease", "erai raws", "erai-raws", "judas", "ember", "asw", "anime time", "horriblesubs",
    "commie", "underwater", "yameii", "toonshub", "tsundere raws", "varyg", "sakura", "anidl",
    "golumpa", "cleo", "dkb", "nyaa", "nc raws", "neosubs", "arid", "smol", "tenrai", "kametsu",
    "ssa", "lostyears", "ohys raws", "leopard raws", "seto", "edge", "exiled destiny", "ryuk",
    "animekaizoku", "animerg", "sallysubs", "turkanime", "animecix", "anizm", "pullcoffee",
}


def _clean_title(s):
    s = re.sub(r"[\[\(].*?[\]\)]", " ", s)          # köşeli / normal parantez
    s = s.replace(".", " ").replace("_", " ")
    s = re.sub(r"\s+-\s*$", " ", s)
    s = re.sub(r"[\s\-–—:\(\[]+$", "", s)
    s = re.sub(r"^\s*[\-–—]+\s*", "", s)
    s = re.sub(r"\s{2,}", " ", s).strip(" -_.")
    return s


def source_family(text):
    t = " " + norm(text) + " "
    if re.search(r" (remux|bdremux|bd remux|blu ?ray|bluray|bdrip|brrip|bd) ", t):
        return "bluray"
    if re.search(r" (web ?dl|webdl|web ?rip|webrip|amzn|nf|dsnp|hmax|atvp|hulu|pcok|pmtp|itunes|web) ", t):
        return "web"
    if re.search(r" (hdtv|pdtv|sdtv) ", t):
        return "hdtv"
    if re.search(r" (dvdrip|dvd ?r|dvdscr|dvd) ", t):
        return "dvd"
    if re.search(r" (cam|hdcam|camrip|ts|hdts|telesync|tc|hdtc|telecine|screener|scr) ", t):
        return "cam"
    return ""


def resolution_of(text):
    m = re.search(r"(?i)(?<![0-9])(2160p|1080p|1080i|720p|576p|480p)", text or "")
    if m:
        return m.group(1).lower()
    if re.search(r"(?i)\b(4k|uhd)\b", text or ""):
        return "2160p"
    return ""


def codec_of(text):
    t = norm(text)
    if re.search(r"\b(x265|h265|h 265|hevc)\b", t):
        return "x265"
    if re.search(r"\b(x264|h264|h 264|avc)\b", t):
        return "x264"
    if re.search(r"\bav1\b", t):
        return "av1"
    if re.search(r"\b(xvid|divx)\b", t):
        return "xvid"
    return ""


def group_of(base):
    """Release grubunu çıkar: '-GROUP' sonu, '-[YTS.MX]' veya '[Group] ...' başı."""
    b = base.strip()
    m = re.search(r"-\s*\[([^\]]+)\]\s*$", b)
    if m:
        return m.group(1)
    m = re.match(r"^\[([^\]]+)\]", b)
    if m and not re.fullmatch(r"[0-9A-Fa-f]{8}|\d+p?", m.group(1)):
        return m.group(1)
    b2 = re.sub(r"\[[^\]]*\]", "", b).strip()
    m = re.search(r"-([A-Za-z0-9]{2,20})$", b2)
    if m:
        g = m.group(1)
        if not re.fullmatch(r"\d+|x26[45]|h26[45]|hevc|aac|ac3|dts", g, re.I):
            return g
    return ""


_MEDIA_EXT_RE = re.compile(r"\.(?:srt|ass|ssa|vtt|sub|mkv|mp4|avi|mov|wmv|m4v|ts|webm|zip|rar|7z)$", re.I)
_TECH_NUM_RE = re.compile(
    r"(?i)(?:\b(?:2160|1080|720|576|480)[pi]\b|\b(?:x|h)\.?(?:264|265)\b|\b(?:8|10)bit\b"
    r"|\b(?:ddp?|ac|aac|dts|eac)\d(?:\.\d)?\b|\b\d{1,2}\.\d{1,3}\b|\b(?:19|20)\d{2}\b)"
)


def episode_in_name(name, allow_bare=False):
    """Bir dosya adından (sezon, bölüm) çıkar.
    allow_bare=True yalnızca arşiv içi dosya eşleştirme için çıplak 2-3 haneli sayıya izin verir."""
    s = (name or "").replace("_", " ")
    stem = _MEDIA_EXT_RE.sub("", s)
    for rx in SE_RES:
        m = rx.search(stem)
        if m:
            return to_int(m.group(1)), to_int(m.group(2))
    m = ANIME_RE.match(stem)
    if m:
        return None, to_int(m.group("ep"))
    for rx in EP_ONLY_RES:
        m = rx.search(stem)
        if m:
            return None, to_int(m.group(1))
    if allow_bare:
        cleaned = _TECH_NUM_RE.sub(" ", stem)
        m = re.search(r"(?<![A-Za-z0-9.])(\d{2,3})(?![A-Za-z0-9.])", cleaned)
        if m:
            return None, to_int(m.group(1))
    return None, None


def _parse_name(base):
    """Dosya adı (uzantısız) → kısmi Query alanları (dict)."""
    q = {}
    raw = base
    s = base.replace("_", " ")

    # 1) Sahne tarzı dizi: S01E05 / 1x05
    se = None
    for rx in SE_RES:
        m = rx.search(s)
        if m:
            se = m
            break
    if se:
        q["season"] = to_int(se.group(1))
        q["episode"] = to_int(se.group(2))
        if se.lastindex and se.lastindex >= 3 and se.group(3):
            q["episode_end"] = to_int(se.group(3))
        title_part = s[: se.start()]
        rest = s[se.end():]
        q["title"] = _clean_title(title_part)
        q["is_series"] = True
    else:
        # 2) Anime / fansub: [Grup] Başlık - 05 (1080p) [HASH]
        am = ANIME_RE.match(s)
        if am and not YEAR_RE.fullmatch(am.group("ep")):
            title_part = am.group("title")
            q["episode"] = to_int(am.group("ep"))
            q["is_series"] = True
            q["is_anime"] = True
            if am.group("group"):
                q["group"] = am.group("group")
            # başlık içinde sezon ipucu
            for rx in SEASON_ONLY_RES:
                m2 = rx.search(title_part)
                if m2:
                    q["season"] = to_int(m2.group(1))
                    title_part = title_part[: m2.start()] + " " + title_part[m2.end():]
                    break
            q["title"] = _clean_title(title_part)
            rest = am.group("rest") or ""
        else:
            # 3) Film: başlığı yıl / kalite etiketinden önce kes
            s2 = s.replace(".", " ")
            cut = None
            for m in YEAR_RE.finditer(s2):
                if m.start() > 0 and s2[: m.start()].strip(" ([-"):
                    cut = m.start()
                    q["year"] = to_int(m.group(1))
                    break
            bm = BOUNDARY_RE.search(s2)
            if bm and bm.start() > 0 and (cut is None or bm.start() < cut):
                cut = bm.start()
            if cut is None:
                # bölüm-only (E05 / Bölüm 5); baştaysa başlık klasör adından gelir
                for rx in EP_ONLY_RES:
                    m = rx.search(s2)
                    if m:
                        q["episode"] = to_int(m.group(1))
                        q["is_series"] = True
                        cut = m.start()
                        break
            title_part = s2[:cut] if cut is not None else s2
            rest = s2[cut:] if cut is not None else ""
            q["title"] = _clean_title(title_part)

    # Yıl (dizi/anime için de)
    if "year" not in q:
        for m in YEAR_RE.finditer(s):
            if m.start() > 0:
                q["year"] = to_int(m.group(1))
                break
    # Başlıkta "(2025)" kalmışsa
    t = q.get("title", "")
    t2 = re.sub(r"\(?\b(19|20)\d{2}\b\)?\s*$", "", t).strip(" -")
    q["title"] = t2 if t2 else t.strip(" -()")
    im = re.search(r"(?i)tt(\d{7,9})", raw)
    if im:
        q["imdb_id"] = "tt" + im.group(1)

    q["source_raw"] = ""
    sm = re.search(r"(?i)(blu-?ray|bdrip|brrip|bd-?remux|remux|web-?dl|webrip|web-?rip|hdtv|dvdrip|hdrip|hdcam|camrip|telesync|hdts)", raw)
    if sm:
        q["source_raw"] = sm.group(1)
    q["source"] = source_family(raw)
    q["resolution"] = resolution_of(raw)
    q["codec"] = codec_of(raw)
    if not q.get("group"):
        q["group"] = group_of(raw)
    return q


GENERIC_NAMES = re.compile(r"(?i)^(video|movie|film|output|untitled|sample|track|index|\d+|e\d{1,3}|ep ?\d{1,3}|b[oö]l[uü]m ?\d+)$")


def parse_media(media):
    """Lua'dan gelen media sözlüğü → Query."""
    media = media or {}
    path = media.get("path") or ""
    filename = media.get("filename") or os.path.basename(path)
    dirname = media.get("dir") or ""
    is_url = bool(media.get("is_url"))
    override = (media.get("title_override") or "").strip()

    base = os.path.splitext(filename)[0] if not is_url else (media.get("title") or filename)
    if is_url and not base:
        base = urllib.parse.unquote(os.path.basename(urllib.parse.urlparse(path).path))
        base = os.path.splitext(base)[0]

    q = Query(path=path, filename=filename, dirname=dirname, is_url=is_url, title_override=override)
    q.fps = to_float(media.get("fps"))
    q.duration = to_float(media.get("duration"))

    src = override or base
    parsed = _parse_name(src)

    # Dosya adı anlamsızsa (video.mkv, 05.mkv, E05.mkv) klasör adını kullan
    title = parsed.get("title") or ""
    if re.fullmatch(r"\d{1,3}", title) and parsed.get("year") is None and parsed.get("episode") is None:
        parsed["episode"] = int(title)          # "05.mkv" → 5. bölüm
        parsed["is_series"] = True
        title = ""
    generic = (not title) or (GENERIC_NAMES.match(title) and parsed.get("year") is None) or len(norm(title)) < 2
    if not override and dirname and generic:
        dname = os.path.basename(os.path.normpath(dirname))
        # "Season 1" klasörüyse bir üstü
        if re.match(r"(?i)^(season|sezon|s)\s*\d+$", dname.strip()):
            parsed_dir = _parse_name(os.path.basename(os.path.dirname(os.path.normpath(dirname))))
            sm = re.search(r"\d+", dname)
            if sm and parsed.get("season") is None:
                parsed["season"] = int(sm.group(0))
        else:
            parsed_dir = _parse_name(dname)
        dtitle = parsed_dir.get("title") or ""
        if dtitle and len(norm(dtitle)) >= 2 and (not GENERIC_NAMES.match(dtitle) or parsed_dir.get("year")):
            parsed["title"] = dtitle
            # "300 (2006)/300.mkv": klasörde yıl var, dosya adı = başlık → film, bölüm değil
            if (parsed.get("episode") is not None and parsed_dir.get("year") and parsed_dir.get("episode") is None
                    and norm(str(parsed["episode"])) in norm(dtitle).split()):
                parsed["episode"] = None
                parsed["is_series"] = False
            for k in ("year", "source", "source_raw", "resolution", "codec", "group"):
                if not parsed.get(k) and parsed_dir.get(k):
                    parsed[k] = parsed_dir[k]
            if parsed.get("episode") is None and parsed_dir.get("episode") is not None:
                parsed["episode"] = parsed_dir["episode"]
                parsed["is_series"] = True
            if parsed.get("season") is None and parsed_dir.get("season") is not None:
                parsed["season"] = parsed_dir["season"]

    for k, v in parsed.items():
        if hasattr(q, k):
            setattr(q, k, v)

    # media-title (mpv) dosya adından farklı ve daha anlamlıysa (URL akışları)
    mt = (media.get("title") or "").strip()
    if is_url and mt and not override:
        p2 = _parse_name(mt)
        if p2.get("title") and len(p2["title"]) > len(q.title or ""):
            for k, v in p2.items():
                if hasattr(q, k) and v not in (None, "", False):
                    setattr(q, k, v)

    if q.episode is not None:
        q.is_series = True
    if q.group and norm(q.group) in ANIME_GROUPS:
        q.is_anime = True

    q.release = _clean_release(base)
    ttoks = set(tokens(q.title))
    q.tokens = [t for t in tokens(q.release) if t not in ttoks and not YEAR_RE.fullmatch(t)]

    # Yerel dosya: boyut + OpenSubtitles hash
    if not is_url and path and os.path.isfile(path):
        try:
            q.filesize = os.path.getsize(path)
            q.moviehash = os_hash(path)
        except Exception as e:
            log("hash hesaplanamadı:", e)
    return q


def _clean_release(base):
    return re.sub(r"\s+", " ", base.replace("_", " ")).strip()


def os_hash(path):
    """OpenSubtitles moviehash (64-bit)."""
    size = os.path.getsize(path)
    if size < 65536 * 2:
        return ""
    longlongformat = "<q"
    bytesize = struct.calcsize(longlongformat)
    h = size
    with open(path, "rb") as f:
        for _ in range(65536 // bytesize):
            buf = f.read(bytesize)
            (l_value,) = struct.unpack(longlongformat, buf)
            h += l_value
            h &= 0xFFFFFFFFFFFFFFFF
        f.seek(max(0, size - 65536), 0)
        for _ in range(65536 // bytesize):
            buf = f.read(bytesize)
            (l_value,) = struct.unpack(longlongformat, buf)
            h += l_value
            h &= 0xFFFFFFFFFFFFFFFF
    return "%016x" % h


# --------------------------------------------------------------------------
# Sonuç puanlama
# --------------------------------------------------------------------------
PROVIDER_BONUS = {
    "altyazidb": 10, "turkcealtyazi": 8, "anizium": 9, "yifysubtitles": 6,
    "gestdown": 6, "subsource": 6, "subdl": 4,
    "opensubtitles": 6, "subtitlecat": -2, "thesubtitledb": 7, "cache": 20,
    "subf2m": 5, "tvsubtitles": 4, "animekalesi": 6, "altyazidb_api": 11,
}


def title_matches(q, text):
    """Sonuç başlığı/release'i sorgu başlığını içeriyor mu (gevşek)."""
    tt = tokens(q.title)
    if not tt:
        return True
    rt = set(tokens(text))
    hit = sum(1 for t in tt if t in rt)
    return hit >= max(1, int(math.ceil(len(tt) * 0.6)))


def score_item(item, q):
    """Bir sonuç sözlüğünü oynatılan dosyaya göre puanla (yüksek = iyi)."""
    s = 0.0
    rels = []
    if item.get("release"):
        rels.append(item["release"])
    for r in item.get("releases") or []:
        if r and r not in rels:
            rels.append(r)
    qrel = norm(q.release)
    qtok = set(q.tokens)
    best_rel = 0.0
    for r in rels:
        rn = norm(r)
        rs = 0.0
        if qrel and rn == qrel:
            rs += 60
        else:
            rt = set(rn.split())
            overlap = len(qtok & rt)
            rs += min(24, overlap * 4)
            fam_i = source_family(r)
            if q.source and fam_i:
                rs += 15 if fam_i == q.source else -20
            res_i = resolution_of(r)
            if q.resolution and res_i:
                rs += 6 if res_i == q.resolution else -4
            if q.group:
                g = norm(q.group).replace("yts mx", "yts")
                if g and (g in rn or g.split()[0] in rt):
                    rs += 15
            c_i = codec_of(r)
            if q.codec and c_i:
                rs += 4 if c_i == q.codec else -2
        best_rel = max(best_rel, rs)
    s += best_rel

    if item.get("hi"):
        s -= 3
    if item.get("machine"):
        s -= 25
    if item.get("hash_match"):
        s += 40

    # dizi / bölüm uyumu
    if q.episode is not None:
        ie, is_ = item.get("episode"), item.get("season")
        if ie is not None and ie == q.episode and (is_ is None or q.season is None or is_ == q.season):
            s += 25
        elif item.get("pack"):
            s += 5 if (is_ is None or q.season is None or is_ == q.season) else -20
        elif ie is not None:
            s -= 60
        elif rels:
            # release adında SxxEyy var mı
            found = False
            for r in rels:
                se, ep = episode_in_name(r)
                if ep is not None:
                    found = True
                    if ep == q.episode and (se is None or q.season is None or se == q.season):
                        s += 15
                    else:
                        s -= 60
                    break
            if not found:
                s -= 5
    else:
        if item.get("episode") is not None or item.get("pack"):
            s -= 40

    iy = item.get("year")
    if q.year and iy and abs(int(iy) - int(q.year)) > 1:
        s -= 30

    # fps
    if q.fps and item.get("fps"):
        f = to_float(item.get("fps"))
        if f:
            s += 8 if abs(f - q.fps) < 0.05 else -10

    # altyazının ait olduğu video süresi (AltyaziDB API `duration`) ile
    # mpv'nin bildirdiği süre tutuyorsa güçlü senkron sinyali
    dur_item = _hms(item.get("duration"))
    if dur_item and getattr(q, "duration", None):
        diff = abs(dur_item - float(q.duration))
        s += 12 if diff <= 2 else (4 if diff <= 6 else (-6 if diff > 30 else 0))

    dl = to_int(item.get("downloads"), 0) or 0
    if dl > 0:
        s += min(10, math.log10(dl + 1) * 3)

    s += PROVIDER_BONUS.get(item.get("provider", ""), 0)
    if item.get("browser_only"):
        s -= 50
    return int(round(s))


# --------------------------------------------------------------------------
# Arşiv açma
# --------------------------------------------------------------------------
def sniff(data, name=""):
    if not data:
        return "empty"
    if data[:4] == b"PK\x03\x04":
        return "zip"
    if data[:6] == b"Rar!\x1a\x07":
        return "rar"
    if data[:6] == b"7z\xbc\xaf'\x1c":
        return "7z"
    if data[:2] == b"\x1f\x8b":
        return "gzip"
    head = data[:4096]
    low = head.lower()
    if b"<html" in low or b"<!doctype html" in low:
        return "html"
    if b"-->" in head or head.lstrip(b"\xef\xbb\xbf\xff\xfe\x00").startswith(b"1") or b"[script info]" in low or b"webvtt" in low:
        return "text"
    ext = os.path.splitext(name or "")[1].lower()
    if ext in SUB_EXTS:
        return "text"
    if ext == ".zip":
        return "zip"
    if ext == ".rar":
        return "rar"
    if ext == ".7z":
        return "7z"
    return "unknown"


def _find_tool(names, extra_paths=()):
    for n in names:
        p = shutil.which(n)
        if p:
            return p
    for p in extra_paths:
        if p and os.path.isfile(p):
            return p
    return None


def find_ffmpeg(cfg=None):
    """ffmpeg'i bul: trsub.conf ffmpeg_path → PATH → yaygın Windows/mpv kurulum yerleri.

    mpv'nin yanında gelen ffmpeg.exe'yi de dener; böylece kullanıcı elle PATH
    düzenlemek zorunda kalmaz.
    """
    cfg = cfg or {}
    explicit = (cfg.get("ffmpeg_path") or "").strip()
    if explicit and os.path.isfile(explicit):
        return explicit
    cands = []
    pf = os.environ.get("ProgramFiles", r"C:\Program Files")
    la = os.environ.get("LOCALAPPDATA", "")
    if la:
        cands += [os.path.join(la, "Microsoft", "WinGet", "Links", "ffmpeg.exe")]
    # backend mpv'nin altında çalışır: <mpv dizini>/scripts/trsub/backend → 3 üst dizin
    here = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
    if os.path.isdir(here):
        cands.append(os.path.join(here, "ffmpeg.exe"))
        cands.append(os.path.join(here, "ffmpeg", "bin", "ffmpeg.exe"))
    cands += [os.path.join(pf, "ffmpeg", "bin", "ffmpeg.exe"),
              "C:\\ffmpeg\\bin\\ffmpeg.exe"]
    return _find_tool(["ffmpeg", "ffmpeg.exe"], cands)


def find_ffprobe(cfg=None):
    cfg = cfg or {}
    explicit = (cfg.get("ffmpeg_path") or "").strip()
    if explicit:
        d = os.path.dirname(explicit)
        probe = os.path.join(d, "ffprobe.exe" if explicit.lower().endswith(".exe") else "ffprobe")
        if os.path.isfile(probe):
            return probe
    ff = find_ffmpeg(cfg)
    if ff:
        probe = os.path.join(os.path.dirname(ff), "ffprobe.exe" if ff.lower().endswith(".exe") else "ffprobe")
        if os.path.isfile(probe):
            return probe
    return _find_tool(["ffprobe", "ffprobe.exe"])


def archive_tools():
    """Kullanılabilir arşiv araçları (öncelik sırasıyla)."""
    pf = os.environ.get("ProgramFiles", r"C:\Program Files")
    pf86 = os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)")
    tools = []
    sz = _find_tool(["7z", "7za", "7zz"], [os.path.join(pf, "7-Zip", "7z.exe"), os.path.join(pf86, "7-Zip", "7z.exe")])
    if sz:
        tools.append(("7z", sz))
    ur = _find_tool(["unrar"], [os.path.join(pf, "WinRAR", "UnRAR.exe"), os.path.join(pf86, "WinRAR", "UnRAR.exe")])
    if ur:
        tools.append(("unrar", ur))
    wr = _find_tool([], [os.path.join(pf, "WinRAR", "WinRAR.exe"), os.path.join(pf86, "WinRAR", "WinRAR.exe")])
    if wr:
        tools.append(("winrar", wr))
    bt = _find_tool(["bsdtar"]) or (shutil.which("tar") if IS_WINDOWS else None)
    if bt:
        tools.append(("tar", bt))
    if not IS_WINDOWS:
        t = shutil.which("tar")
        if t and ("tar", t) not in tools:
            tools.append(("tar", t))
    return tools


def _run_quiet(args, cwd=None, timeout=60):
    kw = {"stdout": subprocess.PIPE, "stderr": subprocess.PIPE, "cwd": cwd, "timeout": timeout}
    if IS_WINDOWS:
        kw["creationflags"] = 0x08000000  # CREATE_NO_WINDOW
    return subprocess.run(args, **kw)


# Zip bomb / aşırı bellek koruması: arşiv içinden tek dosya ve toplam boyut sınırı.
MAX_ARCHIVE_ENTRY_BYTES = 60 * 1024 * 1024
MAX_ARCHIVE_TOTAL_BYTES = 200 * 1024 * 1024


def archive_entry_allowed(size, running_total,
                          entry_limit=MAX_ARCHIVE_ENTRY_BYTES,
                          total_limit=MAX_ARCHIVE_TOTAL_BYTES):
    """Arşivdeki bir üye okunmalı mı? (açılmış boyut sınırları)"""
    try:
        size = int(size or 0)
        running_total = int(running_total or 0)
    except (TypeError, ValueError):
        return False
    if size < 0:
        return False
    if size > entry_limit:
        return False
    if running_total + size > total_limit:
        return False
    return True


def extract_archive(data, name="", depth=0):
    """Arşiv baytları → [(dosya_adı, bayt), ...]. Zip için saf Python, rar/7z için harici araç."""
    kind = sniff(data, name)
    out = []
    if kind == "zip":
        try:
            zf = zipfile.ZipFile(io.BytesIO(data))
        except zipfile.BadZipFile:
            raise ProviderError("bozuk zip dosyası")
        total = 0
        for info in zf.infolist():
            if info.is_dir():
                continue
            if not archive_entry_allowed(info.file_size, total):
                # Şişirilmiş arşiv (zip bomb) veya aşırı büyük dosya: atla.
                continue
            total += int(info.file_size or 0)
            fname = info.filename
            if not (info.flag_bits & 0x800):   # UTF-8 bayrağı yoksa cp437→cp1254 düzelt
                try:
                    fname = fname.encode("cp437").decode("cp1254")
                except Exception:
                    pass
            try:
                content = zf.read(info)
            except RuntimeError:
                raise ProviderError("şifreli zip")
            out.append((os.path.basename(fname) or fname, content))
    elif kind in ("rar", "7z"):
        tools = archive_tools()
        if not tools:
            raise ProviderError("RAR/7z açmak için araç yok — 7-Zip (7-zip.org) veya WinRAR kur")
        tmp = tempfile.mkdtemp(prefix="trsub_")
        try:
            apath = os.path.join(tmp, "a." + ("rar" if kind == "rar" else "7z"))
            with open(apath, "wb") as f:
                f.write(data)
            odir = os.path.join(tmp, "o")
            os.makedirs(odir, exist_ok=True)
            ok = False
            errs = []
            for tname, tpath in tools:
                try:
                    if tname == "7z":
                        r = _run_quiet([tpath, "x", "-y", "-o" + odir, apath])
                    elif tname == "unrar":
                        r = _run_quiet([tpath, "x", "-y", "-o+", apath, odir + os.sep])
                    elif tname == "winrar":
                        r = _run_quiet([tpath, "x", "-y", "-ibck", apath, odir + os.sep])
                    else:
                        r = _run_quiet([tpath, "-xf", apath, "-C", odir])
                    files = [os.path.join(dp, fn) for dp, _, fns in os.walk(odir) for fn in fns]
                    if files:
                        ok = True
                        for fp in files:
                            with open(fp, "rb") as f:
                                out.append((os.path.basename(fp), f.read()))
                        break
                    errs.append("%s: çıkış %s" % (tname, r.returncode))
                except Exception as e:
                    errs.append("%s: %s" % (tname, e))
            if not ok:
                raise ProviderError("arşiv açılamadı (%s)" % "; ".join(errs)[:200])
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
    elif kind == "gzip":
        try:
            out.append((re.sub(r"\.gz$", "", name) or "sub.srt", gzip.decompress(data)))
        except Exception:
            raise ProviderError("gzip açılamadı")
    elif kind == "text":
        out.append((name or "sub.srt", data))
    elif kind == "html":
        raise ProviderError("altyazı yerine HTML sayfa döndü (giriş/engel sayfası olabilir)")
    else:
        raise ProviderError("tanınmayan dosya türü")

    # iç içe arşiv (bir seviye)
    if depth < 2:
        final = []
        for fname, content in out:
            k = sniff(content, fname)
            if k in ("zip", "rar", "7z") and os.path.splitext(fname)[1].lower() in ARCHIVE_EXTS:
                try:
                    final.extend(extract_archive(content, fname, depth + 1))
                    continue
                except ProviderError:
                    pass
            final.append((fname, content))
        out = final
    return out


def pick_subtitle_files(files, q):
    """Arşivden çıkan dosyalar arasından en uygun altyazıları sırala (en iyi önce)."""
    subs = [(n, c) for n, c in files if os.path.splitext(n)[1].lower() in SUB_EXTS and len(c) > 20]
    if not subs:
        return []

    def key(nc):
        n, c = nc
        sc = 0
        ext = os.path.splitext(n)[1].lower()
        sc += {".srt": 30, ".ass": 25, ".ssa": 20, ".vtt": 10, ".sub": 0}.get(ext, 0)
        if q.episode is not None:
            se, ep = episode_in_name(n, allow_bare=True)
            if ep == q.episode and (se is None or q.season is None or se == q.season):
                sc += 100
            elif ep is not None:
                sc -= 100
        rt = set(tokens(n))
        sc += min(20, len(set(q.tokens) & rt) * 4)
        if re.search(r"(?i)forced|zorunlu", n):
            sc -= 40
        if re.search(r"(?i)\b(eng|english|ingilizce)\b", n):
            sc -= 30
        if re.search(r"(?i)\b(tr|tur|turkish|t[uü]rk[cç]e)\b", n):
            sc += 10
        sc += min(5, len(c) / 20000.0)
        return -sc

    subs.sort(key=key)
    return subs


# --------------------------------------------------------------------------
# Metin kodlaması / kaydetme
# --------------------------------------------------------------------------
def decode_subtitle(b):
    if b.startswith(b"\xef\xbb\xbf"):
        return b[3:].decode("utf-8", "replace")
    if b.startswith(b"\xff\xfe") or b.startswith(b"\xfe\xff"):
        try:
            return b.decode("utf-16")
        except Exception:
            pass
    try:
        return b.decode("utf-8")
    except UnicodeDecodeError:
        pass
    return b.decode("cp1254", "replace")


def ensure_dir(p):
    try:
        os.makedirs(p, exist_ok=True)
        return True
    except Exception:
        return False


def dir_writable(p):
    if not p or not os.path.isdir(p):
        return False
    try:
        t = os.path.join(p, ".trsub_w")
        with open(t, "w") as f:
            f.write("x")
        os.remove(t)
        return True
    except Exception:
        return False


def _imdb_cache_path(cfg):
    d = (cfg or {}).get("_cache_dir") or ""
    return os.path.join(d, "imdb_cache.json") if d else ""


def _imdb_cache_get(cfg, key):
    p = _imdb_cache_path(cfg)
    if not p or not os.path.isfile(p):
        return None
    try:
        with open(p, "r", encoding="utf-8") as f:
            data = json.load(f)
        return data.get(key)
    except Exception:
        return None


def _imdb_cache_set(cfg, key, val):
    p = _imdb_cache_path(cfg)
    if not p or not val:
        return
    try:
        ensure_dir(os.path.dirname(p))
        data = {}
        if os.path.isfile(p):
            with open(p, "r", encoding="utf-8") as f:
                data = json.load(f) or {}
        if len(data) > 500:
            data = dict(list(data.items())[-300:])
        data[key] = val
        with open(p, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False)
    except Exception:
        pass


def resolve_imdb_id(http, q, cfg=None):
    """Başlık/yıl/türden anahtarsız IMDb kimliği (tt...) çözer (Cinemeta + IMDb öneri yedeği)."""
    if q.imdb_id:
        return q.imdb_id
    if not q.title:
        return ""
    stype = "series" if (q.is_series or q.episode is not None) else "movie"
    ckey = "%s|%s|%s" % (norm(q.title), q.year or "", stype)
    cached = _imdb_cache_get(cfg, ckey)
    if cached:
        q.imdb_id = cached
        return cached

    qt = norm(q.title)
    qtoks = set(qt.split())

    def _pick_meta(metas):
        best_id = ""
        best_sc = -999
        for idx, m in enumerate(metas or []):
            mid = str(m.get("id") or "")
            if not mid.startswith("tt"):
                continue
            name = str(m.get("name") or "")
            nn = norm(name)
            ym = YEAR_RE.search(str(m.get("releaseInfo") or m.get("year") or ""))
            yr = to_int(ym.group(1)) if ym else None
            sc = 0
            if nn == qt:
                sc += 60
            overlap = len(qtoks & set(nn.split()))
            sc += overlap * 10
            # Cinemeta/IMDb Romaji (Sousou no Frieren → Frieren: Beyond Journey's End) için ilk sıra bonusu
            if idx == 0:
                sc += 18
            elif idx == 1:
                sc += 6
            if q.year and yr:
                sc += 25 if abs(yr - q.year) <= 1 else -35
            if re.search(r"(?i)deleted scenes|making of|mini-anime|recap|special|behind the scenes", name):
                sc -= 30
            if overlap == 0 and idx > 0:
                sc -= 25
            if sc > best_sc:
                best_sc = sc
                best_id = mid
        return best_id if best_sc >= 15 else ""

    # 1) Cinemeta (Stremio resmî katalog — anahtarsız, çok hızlı)
    try:
        u = "https://v3-cinemeta.strem.io/catalog/%s/top/search=%s.json" % (
            stype, urllib.parse.quote(q.title, safe=""))
        data = http.get_json(u, headers={"Accept": "application/json"}, timeout=8)
        found = _pick_meta(data.get("metas") or [])
        if found:
            q.imdb_id = found
            _imdb_cache_set(cfg, ckey, found)
            return found
    except Exception as e:
        log("cinemeta hatası:", e)

    # 2) Yedek: IMDb öneri API'si (anahtarsız)
    try:
        term = ("%s %d" % (q.title, q.year)) if (q.year and stype == "movie") else q.title
        u = "https://v3.sg.media-imdb.com/suggestion/x/%s.json" % urllib.parse.quote(term, safe="")
        data = http.get_json(u, headers={"Accept": "application/json"}, timeout=8)
        want_qids = ("tvseries", "tvminiseries") if stype == "series" else ("movie", "tvmovie")
        metas = []
        for x in data.get("d") or []:
            xid = str(x.get("id") or "")
            if not xid.startswith("tt"):
                continue
            qid = str(x.get("qid") or "").lower()
            if qid and qid not in want_qids:
                continue
            metas.append({"id": xid, "name": x.get("l") or "", "year": x.get("y")})
        found = _pick_meta(metas)
        if found:
            q.imdb_id = found
            _imdb_cache_set(cfg, ckey, found)
            return found
    except Exception as e:
        log("imdb suggest hatası:", e)

    return ""


def release_fit(item, q):
    """Sonucun oynatılan dosyaya ne kadar uyduğunu kısa Türkçe satırlarla anlatır.

    Yalnızca bilgilendirir; puanın yerine geçmez ve senkron garantisi DEĞİLDİR.
    Dönüş: {"level": "good"|"ok"|"weak"|"bad", "lines": [...], "episode": "...", ...}
    """
    rels = []
    if item.get("release"):
        rels.append(item["release"])
    for r in item.get("releases") or []:
        if r and r not in rels:
            rels.append(r)
    lines = []
    flags = []
    level = "ok"

    # 1) Sürüm (release) adı
    qrel = norm(q.release)
    exact = False
    best_overlap = 0
    for r in rels:
        rn = norm(r)
        if qrel and rn == qrel:
            exact = True
        rt = set(rn.split())
        best_overlap = max(best_overlap, len(set(q.tokens) & rt))
    if exact:
        lines.append("Sürüm adı birebir aynı")
        flags.append("release_exact")
        level = "good"
    elif rels:
        if best_overlap >= 3:
            lines.append("Sürüm adı yakın (%d ortak etiket)" % best_overlap)
            flags.append("release_close")
            if level != "good":
                level = "ok"
        else:
            lines.append("Sürüm adı farklı (ortak etiket az)")
            flags.append("release_diff")

    # 2) Kaynak (BluRay / WEB-DL …)
    fam = ""
    for r in rels:
        fam = source_family(r) or fam
    if q.source and fam:
        if fam == q.source:
            lines.append("Kaynak aynı: %s" % fam.upper())
            flags.append("source_same")
        else:
            lines.append("Kaynak farklı: %s ≠ %s" % (fam.upper(), q.source.upper()))
            flags.append("source_diff")
            if level == "good":
                level = "ok"
    # 3) Çözünürlük / fps / süre
    res = ""
    for r in rels:
        res = resolution_of(r) or res
    if q.resolution and res:
        lines.append("Çözünürlük %s" % ("aynı" if res == q.resolution else "farklı (%s)" % res))
        flags.append("res_same" if res == q.resolution else "res_diff")
    fps = to_float(item.get("fps"))
    if q.fps and fps:
        close = abs(fps - q.fps) < 0.1
        lines.append("FPS %s (%s)" % ("aynı" if close else "farklı", str(item.get("fps"))))
        flags.append("fps_same" if close else "fps_diff")
        if not close and level == "good":
            level = "ok"
    dur = _hms(item.get("duration"))
    if dur and getattr(q, "duration", None):
        diff = abs(dur - float(q.duration))
        if diff <= 2:
            lines.append("Video süresi birebir tutuyor")
            flags.append("duration_same")
        elif diff <= 6:
            lines.append("Video süresi çok yakın (%.0f sn)" % diff)
            flags.append("duration_close")

    # 4) Dizi / bölüm
    ep_txt = ""
    ie, is_ = item.get("episode"), item.get("season")
    if q.episode is not None:
        if ie is not None:
            if ie == q.episode and (is_ is None or q.season is None or is_ == q.season):
                ep_txt = "S%02dE%02d bölümüyle aynı" % (q.season or 0, q.episode) if q.season else "E%02d bölümüyle aynı" % q.episode
                lines.append(ep_txt)
                flags.append("ep_same")
            else:
                ep_txt = "Farklı bölüm (S%02dE%02d)" % (is_ or 0, ie)
                lines.append(ep_txt + " — yanlış bölüm olabilir")
                flags.append("ep_diff")
                level = "bad"
        elif item.get("pack"):
            ep_txt = "Sezon paketi"
            lines.append("Sezon paketi — doğru bölüm arşivden seçilir")
            flags.append("pack")
        else:
            for r in rels:
                se, ep = episode_in_name(r)
                if ep is not None:
                    if ep == q.episode and (se is None or q.season is None or se == q.season):
                        ep_txt = "Bölüm numarası dosyayla aynı"
                        lines.append(ep_txt)
                        flags.append("ep_same")
                    else:
                        ep_txt = "Farklı bölüm (S%02dE%02d)" % (se or 0, ep)
                        lines.append(ep_txt + " — yanlış bölüm olabilir")
                        flags.append("ep_diff")
                        level = "bad"
                    break
            if not ep_txt:
                lines.append("Bölüm bilgisi yok — eşleşme garanti değil")
                flags.append("ep_unknown")
    else:
        if ie is not None or item.get("pack"):
            lines.append("Bu bir dizi/bölüm sonucu; film dosyasıyla eşleşmez")
            flags.append("ep_diff")
            level = "bad"
        else:
            lines.append("Film sonucu")
            flags.append("movie")

    if item.get("hash_match"):
        lines.append("Dosya hash'i birebir eşleşiyor (en güçlü sinyal)")
        flags.append("hash")
        level = "good"
    if item.get("machine"):
        lines.append("Makine çevirisi ([MT]) — diyalog uyumu değişebilir")

    if not lines:
        lines.append("Ek uyum bilgisi yok")
    return {
        "level": level,
        "lines": lines,
        "flags": flags,
        "episode": ep_txt,
        "exact_release": exact,
        "hint": "Uyum tahminidir; senkron garantisi değildir. Eşleşmezse eşitle (Alt+S) veya sıradaki sonucu dene.",
    }


def stremio_id_for(imdb_id, q):
    """IMDb ID + Query → (stremio_type, stremio_id)."""
    if q.is_series or q.episode is not None:
        if q.episode is not None:
            se = q.season if q.season is not None else 1
            return "series", "%s:%d:%d" % (imdb_id, se, q.episode)
        return "series", imdb_id
    return "movie", imdb_id


def write_subtitle(content, dest_dir, base, tag="", ext=".srt", lang="tr"):
    """İçeriği UTF-8 (BOM'lu) olarak <base>.tr[.tag].ext adıyla kaydeder; var olanın üstüne yazmaz."""
    path, created, _info = write_subtitle_info(content, dest_dir, base, tag=tag, ext=ext, lang=lang)
    return path, created


def write_subtitle_info(content, dest_dir, base, tag="", ext=".srt", lang="tr"):
    """write_subtitle + koruma ayrıntısı.

    Dönüş: (yol, yeni_mi, info)
    info = {"protected": bool, "same_content": bool, "candidates": [denenen adlar]}
    Hiçbir zaman var olan farklı bir dosyanın üstüne yazmaz; çakışmada yeni ad üretir.
    """
    text = decode_subtitle(content) if isinstance(content, (bytes, bytearray)) else content
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    head = text.lstrip()[:300]
    if head.startswith("[Script Info]") or "[V4+ Styles]" in head or "[V4 Styles]" in head:
        ext = ".ass"
    elif head.startswith("WEBVTT"):
        ext = ".vtt"
    ext = ext if ext in SUB_EXTS else ".srt"
    tag = safe_name(norm(tag).replace(" ", "-"), 24) if tag else ""
    cands = ["%s.%s%s" % (base, lang, ext)]
    if tag:
        cands.append("%s.%s.%s%s" % (base, lang, tag, ext))
    for i in range(2, 50):
        cands.append("%s.%s.%s%d%s" % (base, lang, tag or "alt", i, ext))
    tried = []
    for name in cands:
        p = os.path.join(dest_dir, name)
        tried.append(name)
        if os.path.exists(p):
            try:
                with open(p, "r", encoding="utf-8-sig", errors="replace") as f:
                    if f.read() == text:
                        # aynı içerik zaten var → var olan dosya korunur
                        return p, False, {"protected": True, "same_content": True, "candidates": tried}
            except Exception:
                pass
            continue
        with open(p, "w", encoding="utf-8-sig", newline="\n") as f:
            f.write(text)
        return p, True, {"protected": len(tried) > 1, "same_content": False, "candidates": tried}
    raise ProviderError("kayıt için uygun dosya adı bulunamadı")
