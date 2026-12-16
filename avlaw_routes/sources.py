"""Read a small number of public documents. Never run code or macros from them."""

import posixpath
import time
from datetime import datetime, timezone
from hashlib import sha256
from html.parser import HTMLParser
from io import BytesIO
from urllib.parse import urlencode, urlparse
from urllib.request import HTTPRedirectHandler, Request, build_opener
from xml.etree import ElementTree as ET
from zipfile import ZipFile

HOSTS = {
    "merlin.obs.coe.int",
    "opus.obs.coe.int",
    "slks.dk",
    "oda.ft.dk",
    "www.retsinformation.dk",
    "lovdata.no",
    "www.finlex.fi",
    "opendata.finlex.fi",
}
LIMIT = 12 * 1024 * 1024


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


class HostRedirects(HTTPRedirectHandler):
    """Block off-host or insecure redirects before any second request."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        target = urlparse(newurl)
        require(
            target.scheme == "https" and target.netloc == urlparse(req.full_url).netloc,
            "Source changed host. Review the redirect.",
        )
        return super().redirect_request(req, fp, code, msg, headers, newurl)


class Sources:
    def __init__(self):
        self.manifest = {}
        self.cache = {}
        self.next_finlex = 0.0

    def __call__(self, url, *, form=None):
        data_in = None
        key = url
        if form:
            require(
                url == "https://opus.obs.coe.int/ws/legislations/search",
                "Only the public OPUS search form is supported",
            )
            data_in = urlencode(form).encode("ascii")
            key = f"POST {url} {data_in.decode()}"
        if key not in self.cache:
            p = urlparse(url)
            require(p.scheme == "https" and p.netloc in HOSTS, "Unexpected host")
            if p.netloc == "opendata.finlex.fi":
                time.sleep(max(0.0, self.next_finlex - time.monotonic()))
                self.next_finlex = time.monotonic() + 1.3
            request = Request(
                url, data=data_in, headers={"User-Agent": "av-law-routes/0.1 public research"}
            )
            with build_opener(HostRedirects()).open(request, timeout=22) as response:
                final = urlparse(response.geturl())
                require(
                    final.scheme == "https" and final.netloc == p.netloc,
                    f"Unexpected redirect from {url}",
                )
                data = response.read(LIMIT + 1)
            require(0 < len(data) <= LIMIT, f"Unexpected size at {url}")
            self.manifest[key] = {
                "checked_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                "sha256": sha256(data).hexdigest(),
            }
            self.cache[key] = data
        return self.cache[key]


class Page(HTMLParser):
    def __init__(self, data):
        super().__init__()
        self.chunks, self.links, self.hide = [], [], False
        self.feed(data.decode("utf-8"))
        self.close()
        self.text = norm(" ".join(self.chunks))

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style", "noscript", "svg"):
            self.hide = True
        if tag == "a" and not self.hide:
            self.links.append(dict(attrs).get("href") or "")

    def handle_endtag(self, tag):
        if tag in ("script", "style", "noscript", "svg"):
            self.hide = False

    def handle_data(self, data):
        if not self.hide and data.strip():
            self.chunks.append(data)


def xml(data):
    require(b"<!DOCTYPE" not in data.upper(), "Unexpected XML declaration")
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
