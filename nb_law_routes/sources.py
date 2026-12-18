"""Read a small number of public documents. Never run code or macros from them.

Only official primary-source hosts are allowed. Every response is size-limited,
hashed (SHA-256) and recorded in a manifest with the time of the check.
"""

import posixpath
import time
from datetime import datetime, timezone
from hashlib import sha256
from html.parser import HTMLParser
from io import BytesIO
from urllib.error import HTTPError, URLError
from urllib.parse import urlparse, urlunparse
from urllib.request import HTTPRedirectHandler, Request, build_opener
from urllib.robotparser import RobotFileParser
from xml.etree import ElementTree as ET
from zipfile import ZipFile

USER_AGENT = "nb-law-routes/0.3 public research (+stdlib urllib)"

# Tier 1: live official endpoints. Tier 2 hosts are resolved to URLs for a human
# to export from; their documents are verified offline from saved snapshots.
HOSTS = {
    # Denmark
    "oda.ft.dk",
    "www.retsinformation.dk",
    "slks.dk",
    # Norway
    "lovdata.no",
    "data.stortinget.no",
    "www.stortinget.no",
    # Finland
    "www.finlex.fi",
    "opendata.finlex.fi",
    # Sweden
    "www.riksdagen.se",
    "data.riksdagen.se",
    "www.svenskforfattningssamling.se",
    "svenskforfattningssamling.se",
    "mediemyndigheten.se",
    # Latvia
    "www.saeima.lv",
    "titania.saeima.lv",
    "likumi.lv",
    "www.vestnesis.lv",
    "www.neplp.lv",
    # Lithuania (Tier 2: snapshot verification)
    "e-seimas.lrs.lt",
    "www.e-tar.lt",
    "www.rtk.lt",
    "www.lkc.lt",
    # Estonia (Tier 2: snapshot verification)
    "www.riigikogu.ee",
    "www.riigiteataja.ee",
    "ttja.ee",
    "adr.rik.ee",
    # European Union and Council of Europe primary repositories
    "publications.europa.eu",
    "eur-lex.europa.eu",
    "hudoc.echr.coe.int",
}

# Hosts the link healer may read to *detect* a broken archive capture. Never a source of law.
ARCHIVE_HOSTS = {"web.archive.org"}

TIER_1 = ("FI", "DK", "NO", "SE", "LV", "EU-CELLAR", "ECHR-HUDOC")
TIER_2 = ("LT", "EE")

LIMIT = 12 * 1024 * 1024
MIN_INTERVAL = 1.1
FINLEX_INTERVAL = 1.3
# CELLAR answers content negotiation with 303 redirects inside its own host.
CROSS_SCHEME_REDIRECT_HOSTS = {"publications.europa.eu"}


class Review(ValueError):
    """Insufficient or changed evidence."""


def require(condition, reason):
    if not condition:
        raise Review(reason)


def one(items, label):
    items = list(items)
    require(len(items) == 1, f"{label} expected one match, got {len(items)}")
    return items[0]


def norm(s):
    return " ".join(s.split())


def digest(s):
    return sha256(s.encode("utf-8")).hexdigest()


def sha256_bytes(data):
    return sha256(data).hexdigest()


def safe_redirect(current_url, new_url):
    """Return the URL to follow, or raise Review. Same host only; https only.

    publications.europa.eu may answer with http:// redirects to its own host
    (CELLAR content negotiation); those are upgraded to https before following.
    """
    cur, new = urlparse(current_url), urlparse(new_url)
    require(new.hostname == cur.hostname, "Source changed host. Review the redirect.")
    if new.scheme == "http" and new.hostname in CROSS_SCHEME_REDIRECT_HOSTS:
        new = new._replace(scheme="https", netloc=new.hostname)
    require(new.scheme == "https", "Insecure redirect. Review the redirect.")
    return urlunparse(new)


class HostRedirects(HTTPRedirectHandler):
    """Block off-host or insecure redirects before any second request."""

    max_redirections = 5

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        target = safe_redirect(req.full_url, newurl)
        return super().redirect_request(req, fp, code, msg, headers, target)


def classify_error(exc):
    """Name a failed live check honestly: blocked, HTTP status, timeout or other."""
    text = f"{type(exc).__name__}: {exc}"
    if isinstance(exc, HTTPError):
        return {"state": "HTTP_ERROR", "status": exc.code, "detail": text}
    reason = getattr(exc, "reason", None)
    if "Tunnel connection failed: 403" in text or "403 Forbidden" in str(reason or ""):
        return {"state": "BLOCKED", "status": 403, "detail": text}
    if isinstance(exc, TimeoutError) or "timed out" in text:
        return {"state": "TIMEOUT", "status": None, "detail": text}
    if isinstance(exc, URLError):
        return {"state": "FAILED", "status": None, "detail": text}
    if isinstance(exc, Review):
        return {"state": "REVIEW", "status": None, "detail": text}
    return {"state": "FAILED", "status": None, "detail": text}


class Response:
    __slots__ = ("url", "final_url", "status", "headers", "body")

    def __init__(self, url, final_url, status, headers, body):
        self.url, self.final_url, self.status = url, final_url, status
        self.headers, self.body = dict(headers or {}), body


class Sources:
    """Polite, allowlisted, hashed fetcher. Callable: fetch(url) -> bytes."""

    def __init__(self, *, opener=None, hosts=None, min_interval=MIN_INTERVAL, robots=False,
                 clock=time.monotonic, sleep=time.sleep):
        self.manifest = {}
        self.cache = {}
        self.hosts = set(HOSTS if hosts is None else hosts)
        self.min_interval = min_interval
        self.robots = robots
        self._robots = {}
        self._next = {}
        self.clock, self.sleep = clock, sleep
        self.opener = opener or build_opener(HostRedirects())

    def _wait(self, host):
        interval = FINLEX_INTERVAL if host == "opendata.finlex.fi" else self.min_interval
        delay = self._next.get(host, 0.0) - self.clock()
        if delay > 0:
            self.sleep(delay)
        self._next[host] = self.clock() + interval

    def allowed_by_robots(self, url):
        p = urlparse(url)
        if p.hostname not in self._robots:
            rp = RobotFileParser()
            try:
                raw = self.response(f"https://{p.hostname}/robots.txt", check_robots=False,
                                    accept_status=(200, 404, 410)).body
                rp.parse(raw.decode("utf-8", "replace").splitlines())
            except (OSError, Review, ValueError):
                rp.parse([])  # unreachable robots.txt: do not invent a prohibition
            self._robots[p.hostname] = rp
        return self._robots[p.hostname].can_fetch(USER_AGENT, url)

    def response(self, url, *, headers=None, check_robots=None, accept_status=(200,)):
        p = urlparse(url)
        require(p.scheme == "https" and p.hostname in self.hosts | ARCHIVE_HOSTS,
                f"Unexpected host {p.hostname!r}")
        require(p.username is None and p.password is None and p.port in (None, 443),
                "Credentials or ports are not accepted in source URLs")
        if (self.robots if check_robots is None else check_robots):
            require(self.allowed_by_robots(url), f"robots.txt disallows {url}")
        key = url + "".join(f"|{k}={v}" for k, v in sorted((headers or {}).items()))
        if key in self.cache:
            return self.cache[key]
        self._wait(p.hostname)
        h = {"User-Agent": USER_AGENT}
        h.update(headers or {})
        try:
            with self.opener.open(Request(url, headers=h), timeout=22) as resp:
                status = getattr(resp, "status", None) or resp.getcode()
                final = resp.geturl()
                hdrs = dict(resp.headers.items()) if hasattr(resp, "headers") else {}
                data = resp.read(LIMIT + 1)
        except HTTPError as exc:
            if accept_status is not None and exc.code not in accept_status:
                exc.close()
                raise
            try:
                status, final, hdrs, data = (
                    exc.code,
                    url,
                    dict(exc.headers.items()),
                    exc.read(LIMIT + 1),
                )
            finally:
                exc.close()
        require(urlparse(final).hostname == p.hostname and urlparse(final).scheme == "https",
                f"Unexpected redirect from {url}")
        require(len(data) <= LIMIT, f"Unexpected size at {url}")
        self.manifest[key] = {
            "checked_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "status": status,
            "bytes": len(data),
            "sha256": sha256_bytes(data),
        }
        resp = Response(url, final, status, hdrs, data)
        self.cache[key] = resp
        return resp

    def __call__(self, url, *, headers=None):
        resp = self.response(url, headers=headers)
        # HTTP 202 (a WAF challenge) and other non-200 answers are never evidence.
        require(resp.status == 200, f"HTTP {resp.status} at {url} is not a document")
        require(0 < len(resp.body), f"Empty response at {url}")
        return resp.body


class Page(HTMLParser):
    def __init__(self, data):
        super().__init__(convert_charrefs=True)
        self.chunks, self.links, self.hide = [], [], 0
        self.feed(data.decode("utf-8", "replace") if isinstance(data, bytes) else data)
        self.close()
        self.text = norm(" ".join(self.chunks))

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style", "noscript", "svg", "template"):
            self.hide += 1
        if tag == "a" and not self.hide:
            self.links.append(dict(attrs).get("href") or "")

    def handle_endtag(self, tag):
        if tag in ("script", "style", "noscript", "svg", "template") and self.hide:
            self.hide -= 1

    def handle_data(self, data):
        if not self.hide and data.strip():
            self.chunks.append(data)


def xml(data):
    require(b"<!DOCTYPE" not in data.upper() and b"<!ENTITY" not in data.upper(),
            "Unexpected XML declaration")
    return ET.fromstring(data)


def sheet(data, name):
    """Read values in one .xlsx worksheet by relationship, ignoring styling."""
    with ZipFile(BytesIO(data)) as z:
        require(sum(i.file_size for i in z.infolist()) < 48 * 1024**2, "Workbook too large")

        def read(path):
            return xml(z.read(path))

        shared = []
        if "xl/sharedStrings.xml" in z.namelist():
            shared = [
                "".join(t.text or "" for t in s.findall(".//{*}t"))
                for s in read("xl/sharedStrings.xml").findall("{*}si")
            ]
        doc = one(
            (s for s in read("xl/workbook.xml").findall(".//{*}sheet") if s.get("name") == name),
            f"sheet {name}",
        )
        rid = doc.attrib["{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id"]
        path = one(
            (r.attrib["Target"] for r in read("xl/_rels/workbook.xml.rels") if r.get("Id") == rid),
            "worksheet path",
        )
        path = posixpath.normpath(posixpath.join("xl", path)).lstrip("/")
        require(path.startswith("xl/worksheets/"), "Unexpected worksheet path")
        result = {}
        for row in read(path).findall(".//{*}row"):
            cells = {}
            for cell in row.findall("{*}c"):
                addr = cell.attrib["r"]
                if cell.find("{*}f") is not None:
                    continue  # cached formula outputs can be stale
                val = cell.findtext("{*}v", "")
                if cell.get("t") == "s":
                    val = shared[int(val)]
                if cell.get("t") == "inlineStr":
                    val = "".join(t.text or "" for t in cell.findall(".//{*}t"))
                if val:
                    cells[addr.rstrip("0123456789")] = norm(val.replace("_x000D_", " "))
            result[int(row.attrib["r"])] = cells
        return result
