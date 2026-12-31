"""The page reader, tested against a small server on this computer."""
import socket
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

from verifact import fetch as f

LONG = "<p>" + "Uber fares rose in 2023. " * 20 + "</p>"


@pytest.mark.parametrize("url", [
    "http://127.0.0.1/", "http://localhost/", "http://10.0.0.5/", "http://192.168.1.1/",
    "http://169.254.169.254/latest/meta-data/",   # where cloud servers keep secrets
    "http://[::1]/", "http://[::ffff:127.0.0.1]/", "http://0.0.0.0/", "http://2130706433/",
])
def test_private_addresses_are_refused(url):
    with pytest.raises(f.Unreadable, match="private"):
        f.fetch(url)


@pytest.mark.parametrize("url", ["file:///etc/passwd", "ftp://a.com/x", "https://a.com:22/"])
def test_only_normal_web_links(url):
    with pytest.raises(f.Unreadable):
        f.fetch(url)


def test_one_private_address_among_public_ones_is_refused(monkeypatch):
    monkeypatch.setattr(socket, "getaddrinfo", lambda *a, **k: [
        (0, 0, 0, "", ("93.184.216.34", 80)), (0, 0, 0, "", ("10.0.0.1", 80))])
    with pytest.raises(f.Unreadable, match="private"):
        f.fetch("http://sneaky.example/")


def test_clutter_is_removed():
    title, text = f.to_text("<title>T</title><nav>Menu</nav><script>x()</script>Intro<p>One</p><p>Two <b>bold</b></p>")
    assert title == "T" and text == "Intro\nOne\nTwo bold"


@pytest.fixture
def site(monkeypatch):
    """Serve pages locally, and let only the name 'site.test' through the check."""
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            seen.append(self.headers["Host"])
            routes = {
                "/ok": (200, "text/html; charset=utf-8", LONG),
                "/pdf": (200, "application/pdf", "x"),
                "/tiny": (200, "text/html", "<p>hi</p>"),
                "/blocked": (403, "text/html", "no"),
            }
            if self.path == "/to-ok":
                return self.reply(302, "", "", "/ok")
            if self.path == "/to-private":
                return self.reply(302, "", "", "http://127.0.0.1/secret")
            if self.path == "/loop":
                return self.reply(302, "", "", "/loop")
            self.reply(*routes.get(self.path, (404, "text/html", "gone")))

        def reply(self, status, kind, body, location=None):
            self.send_response(status)
            if location:
                self.send_header("Location", location)
            self.send_header("Content-Type", kind)
            self.send_header("Content-Length", str(len(body.encode())))
            self.end_headers()
            self.wfile.write(body.encode())

        def log_message(self, *args):
            pass

    seen = []
    server = HTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    real_check, real_copy = f._public_address, f.httpx.URL.copy_with
    monkeypatch.setattr(f, "_public_address", lambda host, port:
                        "127.0.0.1" if host == "site.test" else real_check(host, port))
    monkeypatch.setattr(f.httpx.URL, "copy_with", lambda self, **k:
                        real_copy(self, **{**k, "port": server.server_port}))
    yield seen
    server.shutdown()


def test_reads_a_page_and_sends_the_real_host_name(site):
    page = f.fetch("http://site.test/ok")
    assert "Uber fares rose in 2023." in page.text
    assert site == ["site.test"]


def test_follows_a_redirect(site):
    assert f.fetch("http://site.test/to-ok").url == "http://site.test/ok"


@pytest.mark.parametrize("path,message", [
    ("/missing", "doesn't exist"), ("/blocked", "blocked"), ("/pdf", "PDF"),
    ("/tiny", "almost no"), ("/loop", "too many"), ("/to-private", "private"),
])
def test_problems_are_explained(site, path, message):
    with pytest.raises(f.Unreadable, match=message):
        f.fetch("http://site.test" + path)


def test_long_pages_are_marked_as_cut(site, monkeypatch):
    monkeypatch.setattr(f, "MAX_CHARS", 250)
    assert f.fetch("http://site.test/ok").truncated
