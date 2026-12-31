"""Open a cited web page and return its readable text.

The links come from strangers, and this code runs on a server. So a link must
not be able to reach anything private: every address is checked to be public,
and the connection then goes to that exact address, so a site cannot pass the
check and swap in a private one afterwards. Redirects are checked the same way.
"""

import ipaddress
import socket
import time
from dataclasses import dataclass
from urllib.parse import urljoin

import httpx
from bs4 import BeautifulSoup

MAX_BYTES = 3_000_000
MAX_CHARS = 120_000
MAX_REDIRECTS = 5
TIMEOUT_SECONDS = 15
USER_AGENT = "Mozilla/5.0 (compatible; verifact/0.1; +https://github.com/parajulimanish07/verifact)"


class Unreadable(Exception):
    """The page could not be read. The message is shown to the user."""


@dataclass
class Page:
    url: str
    title: str
    text: str
    truncated: bool = False


def _public_address(host: str, port: int) -> str:
    try:
        found = socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)
    except (socket.gaierror, UnicodeError):
        raise Unreadable("This website doesn't exist.")
    addresses = [item[4][0] for item in found]
    for address in addresses:
        ip = ipaddress.ip_address(address.split("%")[0])
        ip = getattr(ip, "ipv4_mapped", None) or ip
        if not ip.is_global or ip.is_multicast:
            raise Unreadable("This link points to a private address.")
    # Prefer IPv4: many hosts, including serverless ones, have no IPv6 route.
    return next((a for a in addresses if ":" not in a), addresses[0])


def _get(client: httpx.Client, url: str, deadline: float):
    """One request, no redirects. Returns (status, headers, body)."""
    try:
        target = httpx.URL(url)
    except httpx.InvalidURL:
        raise Unreadable("This isn't a valid link.")
    if target.scheme not in ("http", "https") or not target.host:
        raise Unreadable("This isn't a web link.")
    port = target.port or (443 if target.scheme == "https" else 80)
    if port not in (80, 443):
        raise Unreadable("This link uses an unusual port.")

    address = _public_address(target.host, port)
    with client.stream(
        "GET",
        target.copy_with(host=address, username=None, password=None),
        headers={"Host": target.netloc.decode().rpartition("@")[2],
                 "User-Agent": USER_AGENT,
                 "Accept": "text/html,text/plain;q=0.9"},
        extensions={"sni_hostname": target.host},
    ) as response:
        body = b""
        if response.status_code == 200:
            for chunk in response.iter_bytes():
                body += chunk
                if len(body) > MAX_BYTES:
                    break
                if time.monotonic() > deadline:
                    raise Unreadable("The page took too long to load.")
        return response.status_code, response.headers, body[:MAX_BYTES], len(body) > MAX_BYTES


def to_text(html) -> tuple:
    """Return (title, text) with menus, scripts and other clutter removed."""
    soup = BeautifulSoup(html, "html.parser")
    title = soup.title.get_text(" ", strip=True) if soup.title else ""
    for tag in soup(["title", "script", "style", "noscript", "template", "svg", "nav", "footer", "form"]):
        tag.decompose()
    for tag in soup(["p", "div", "li", "br", "tr", "h1", "h2", "h3", "h4", "h5", "h6",
                     "section", "article", "blockquote", "table"]):
        tag.insert(0, "\n")
        tag.append("\n")
    for tag in soup(["td", "th"]):
        tag.append(" ")
    lines = (" ".join(line.split()) for line in soup.get_text().splitlines())
    return title, "\n".join(line for line in lines if line)


def fetch(url: str) -> Page:
    deadline = time.monotonic() + TIMEOUT_SECONDS
    try:
        # trust_env=False: a proxy setting would bypass the address check.
        with httpx.Client(timeout=8, follow_redirects=False, trust_env=False) as client:
            for _ in range(MAX_REDIRECTS + 1):
                if time.monotonic() > deadline:
                    raise Unreadable("The page took too long to load.")
                status, headers, body, cut = _get(client, url, deadline)
                if status in (301, 302, 303, 307, 308) and headers.get("location"):
                    url = urljoin(url, headers["location"])
                    continue
                break
            else:
                raise Unreadable("The link redirects too many times.")
    except httpx.TimeoutException:
        raise Unreadable("The page took too long to load.")
    except httpx.HTTPError:
        raise Unreadable("The website didn't respond properly.")

    if status in (404, 410):
        raise Unreadable("This page doesn't exist (error %d)." % status)
    if status in (401, 402, 403, 429):
        raise Unreadable("The website blocked the checker or needs a login.")
    if status != 200:
        raise Unreadable("The website returned error %d." % status)

    kind = headers.get("content-type", "").split(";")[0].strip().lower()
    if kind in ("text/html", "application/xhtml+xml", ""):
        title, text = to_text(body)
    elif kind.startswith("text/"):
        title, text = "", body.decode("utf-8", errors="replace")
    elif kind == "application/pdf":
        raise Unreadable("This is a PDF, which the checker can't read yet.")
    else:
        raise Unreadable("This link isn't a readable web page.")

    if len(text) < 200:
        raise Unreadable("The page has almost no readable text.")
    return Page(url, title, text[:MAX_CHARS], truncated=cut or len(text) > MAX_CHARS)
