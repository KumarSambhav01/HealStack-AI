"""Real connections to small servers on this computer."""
import http.server
import socket
import ssl
import threading
import time

import pytest

from backend.app.core.config import settings
from backend.app.monitoring import http_probe
from backend.app.monitoring.http_probe import is_public, parse_address, probe

REAL_RESOLVE = http_probe.resolve


@pytest.fixture(autouse=True)
def allow_this_computer(monkeypatch):
    monkeypatch.setattr(http_probe, "resolve", REAL_RESOLVE)
    monkeypatch.setattr(settings, "ALLOW_PRIVATE_ADDRESSES", True)


@pytest.fixture
def web_server():
    seen = []

    class Handler(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            seen.append((self.path, dict(self.headers)))
            status = int(self.path.strip("/").split("/")[0] or 200)
            self.send_response(status)
            if status == 302:
                self.send_header("Location", self.path.split("to=", 1)[1])
            self.end_headers()

        def log_message(self, *args):
            pass

    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    server.address = f"http://127.0.0.1:{server.server_port}"
    server.seen = seen
    yield server
    server.shutdown()
    server.server_close()


@pytest.fixture
def raw_server():
    """Answers every connection with what `behave` does to the socket."""
    listener = socket.create_server(("127.0.0.1", 0))

    def start(behave):
        def serve():
            try:
                connection, _ = listener.accept()
                with connection:
                    behave(connection)
            except OSError:
                pass

        threading.Thread(target=serve, daemon=True).start()
        return f"http://127.0.0.1:{listener.getsockname()[1]}/"

    yield start
    listener.close()


def test_good_answer(web_server):
    result = probe(f"{web_server.address}/200/health?x=1")
    assert (result.problem, result.status_code) == (None, 200)
    assert 0 <= result.response_ms < 5000
    path, headers = web_server.seen[0]
    assert path == "/200/health?x=1"
    assert headers["Host"] == web_server.address[7:]
    assert headers["User-Agent"].startswith("HealStack/")


@pytest.mark.parametrize("status", [404, 500, 503])
def test_error_answers(web_server, status):
    result = probe(f"{web_server.address}/{status}")
    assert (result.problem, result.status_code) == ("STATUS", status)


def test_redirects(web_server):
    assert probe(f"{web_server.address}/302/?to=/200").status_code == 200
    loop = web_server.address + "/302/?to=" + "/302/?to=" * 3 + "/200"
    assert probe(loop).problem == "REDIRECTS"
    for target in ("ftp://x/", "file:///etc/passwd", "http://a:b@x/"):
        url = f"{web_server.address}/302/?to={target}"
        assert probe(url).problem == "REDIRECTS"


def test_nothing_listens():
    with socket.create_server(("127.0.0.1", 0)) as listener:
        port = listener.getsockname()[1]
    assert probe(f"http://127.0.0.1:{port}/").problem == "REFUSED"


def test_no_proper_answer(raw_server):
    assert probe(raw_server(lambda s: s.recv(100))).problem == "CLOSED"


def test_garbage_answer(raw_server):
    url = raw_server(lambda s: (s.recv(999), s.sendall(b"hello\r\n\r\n")))
    assert probe(url).problem == "CLOSED"


def test_silence_has_a_time_limit(raw_server, monkeypatch):
    monkeypatch.setattr(http_probe, "TIME_LIMIT_SECONDS", 0.5)
    assert probe(raw_server(lambda s: time.sleep(3))).problem == "TIMEOUT"


def test_slow_drip_has_a_time_limit(raw_server, monkeypatch):
    """One byte at a time would keep a simple timeout waiting for ever."""
    monkeypatch.setattr(http_probe, "TIME_LIMIT_SECONDS", 1)

    def drip(connection):
        for _ in range(100):
            connection.sendall(b"H")
            time.sleep(0.1)

    started = time.monotonic()
    assert probe(raw_server(drip)).problem == "TIMEOUT"
    assert time.monotonic() - started < 3


def test_tls_handshake_has_a_time_limit(raw_server, monkeypatch):
    monkeypatch.setattr(http_probe, "TIME_LIMIT_SECONDS", 0.5)
    url = raw_server(lambda s: time.sleep(3)).replace("http:", "https:")
    assert probe(url).problem == "TIMEOUT"


def test_untrusted_certificate(raw_server, monkeypatch):
    class Refusing:
        def wrap_socket(self, *args, **options):
            raise ssl.SSLCertVerificationError("expired")

    monkeypatch.setattr(http_probe, "_tls", Refusing)
    url = raw_server(lambda s: s.recv(100)).replace("http:", "https:")
    assert probe(url).problem == "CERTIFICATE"


def test_unknown_name(monkeypatch):
    def fail(*args, **options):
        raise socket.gaierror("unknown")

    monkeypatch.setattr(http_probe.socket, "getaddrinfo", fail)
    assert probe("https://nowhere.example").problem == "DNS"


# Private networks


@pytest.fixture
def public_only(monkeypatch):
    monkeypatch.setattr(settings, "ALLOW_PRIVATE_ADDRESSES", False)


@pytest.mark.parametrize("address", [
    "127.0.0.1", "10.0.0.1", "172.17.0.1", "192.168.1.1", "169.254.169.254",
    "100.64.0.1", "0.0.0.0", "224.0.0.1", "255.255.255.255", "::1", "::",
    "fe80::1", "fe80::1%eth0", "fd00::1", "ff02::1", "::ffff:127.0.0.1",
    "::ffff:10.0.0.1", "64:ff9b::7f00:1", "2002:7f00:1::"
])
def test_private_addresses(address):
    assert not is_public(address)


def test_public_addresses():
    assert is_public("93.184.215.14") and is_public("2606:4700::1111")


@pytest.mark.parametrize("host", [
    "127.0.0.1", "[::1]", "2130706433", "0x7f000001", "127.1", "0",
    "[::ffff:127.0.0.1]"
])
def test_no_way_to_this_computer(web_server, public_only, monkeypatch, host):
    monkeypatch.setattr(
        http_probe, "PORTS", {*http_probe.PORTS, web_server.server_port}
    )
    result = probe(f"http://{host}:{web_server.server_port}/200")
    assert result.problem in ("PRIVATE", "DNS")
    assert web_server.seen == []


def test_one_private_address_is_enough_to_refuse(public_only, monkeypatch):
    monkeypatch.setattr(
        http_probe.socket, "getaddrinfo", lambda *args, **options: [
            (socket.AF_INET, 1, 6, "", ("93.184.215.14", 80)),
            (socket.AF_INET, 1, 6, "", ("10.0.0.1", 80))
        ]
    )
    assert probe("http://mixed.example").problem == "PRIVATE"


def test_the_tested_address_is_the_one_used(public_only, monkeypatch):
    """A name that changes between the test and the connection."""
    answers = iter(["93.184.215.14", "127.0.0.1"])
    monkeypatch.setattr(
        http_probe.socket, "getaddrinfo", lambda *args, **options: [
            (socket.AF_INET, 1, 6, "", (next(answers), 80))
        ]
    )
    used = []

    def connect(address, timeout):
        used.append(address)
        raise ConnectionRefusedError

    monkeypatch.setattr(http_probe.socket, "create_connection", connect)
    probe("http://changing.example")
    assert used == [("93.184.215.14", 80)]


def test_redirect_into_the_network(web_server, public_only, monkeypatch):
    port = web_server.server_port
    monkeypatch.setattr(http_probe, "PORTS", {80, port})
    real = http_probe.socket.create_connection
    monkeypatch.setattr(
        http_probe.socket, "getaddrinfo", lambda host, *args, **options: [(
            socket.AF_INET, 1, 6, "",
            ("93.184.215.14" if host == "nice.example" else "127.0.0.1", port)
        )]
    )
    monkeypatch.setattr(
        http_probe.socket, "create_connection",
        lambda address, timeout: real(("127.0.0.1", port), timeout)
    )
    url = f"http://nice.example:{port}/302/?to=http://inside.example:{port}/200"
    assert probe(url).problem == "PRIVATE"
    assert len(web_server.seen) == 1


@pytest.mark.parametrize("url", [
    "ftp://example.com", "javascript:alert(1)", "file:///etc/passwd", "",
    "http://", "http://user:pass@example.com", "http://example.com:22",
    "http://example.com:99999", "http://localhost:3000", "http://pc.local",
    "http://exa mple.com", "http://example.com/a\r\nX: y", "http://a..b",
    "https://example.com/" + "a" * 500
])
def test_bad_addresses(public_only, url):
    with pytest.raises(ValueError):
        parse_address(url)


@pytest.mark.parametrize("url, clean", [
    ("example.com", "https://example.com/"),
    (" HTTP://Example.com:8080/a?b=c#d ", "http://example.com:8080/a?b=c"),
    ("https://münchen.example", "https://xn--mnchen-3ya.example/")
])
def test_addresses_are_cleaned(public_only, url, clean):
    assert parse_address(url).geturl() == clean
