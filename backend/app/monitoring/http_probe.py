"""
Opens an address that a stranger typed in. Without care, such an address could
make this server look into its own network. So the rules are:

- Only http and https, on ports that web servers use.
- Every address behind the name must be on the public internet, and the
  connection goes to exactly the address that was tested. The name is not
  looked up a second time, because the answer could have changed.
- Redirects are followed by hand, and each target has to pass again.
- The whole check has a time limit, and the content is never read.
"""
import http.client
import ipaddress
import socket
import ssl
import threading
import time
from dataclasses import dataclass
from functools import lru_cache
from typing import List, Optional
from urllib.parse import SplitResult, urljoin, urlsplit

from backend.app.core.config import settings

TIME_LIMIT_SECONDS = 10

MAX_REDIRECTS = 3

PORTS = {
    80, 443, 4000, 9000,
    *range(3000, 3011), *range(5000, 5011), *range(8000, 9000)
}

# These hide another address inside. The ipaddress module calls them global.
TUNNELS = [
    ipaddress.ip_network(network) for network in ("64:ff9b::/96", "2002::/16")
]


@dataclass
class ProbeResult:
    # None if all is well, otherwise a key of outage_cause.PROBLEMS or STATUS
    problem: Optional[str]
    status_code: Optional[int] = None
    response_ms: Optional[int] = None


class ProbeError(Exception):
    def __init__(self, problem: str):
        super().__init__(problem)
        self.problem = problem


def parse_address(url: str) -> SplitResult:
    """Raises ValueError with a message for the person who typed it."""
    url = url.strip()

    if "://" not in url:
        url = f"https://{url}"

    if len(url) > 500 or any(c.isspace() or ord(c) < 32 for c in url):
        raise ValueError("This is not a valid address.")

    try:
        parts = urlsplit(url)
        port = parts.port
        # Names with special letters, such as münchen.example
        host = (parts.hostname or "").encode("idna").decode()
    except ValueError:
        raise ValueError("This is not a valid address.")

    if parts.scheme not in ("http", "https") or not host:
        raise ValueError("The address must start with http:// or https://")

    if parts.username is not None or parts.password is not None:
        raise ValueError("Leave the user name and password out of the address.")

    if not settings.ALLOW_PRIVATE_ADDRESSES:
        if port is not None and port not in PORTS:
            raise ValueError(f"Port {port} can't be checked.")
        if host == "localhost" or host.endswith((".local", ".localhost")):
            raise ValueError(
                "This address only works on your own computer. HealStack "
                "needs one that is on the internet."
            )

    if ":" in host:
        host = f"[{host}]"
    netloc = host if port is None else f"{host}:{port}"

    try:
        path = parts.path.encode("ascii").decode() or "/"
        query = parts.query.encode("ascii").decode()
    except UnicodeEncodeError:
        raise ValueError("Write special characters in the address as %XX.")

    return SplitResult(parts.scheme, netloc, path, query, "")


def is_public(address: str) -> bool:
    ip = ipaddress.ip_address(address.split("%")[0])

    if ip.version == 6:
        if ip.ipv4_mapped:
            ip = ip.ipv4_mapped
        elif any(ip in network for network in TUNNELS):
            return False

    return ip.is_global and not ip.is_multicast


def resolve(host: str, port: int) -> List[str]:
    try:
        found = socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)
    except (OSError, UnicodeError):
        raise ProbeError("DNS")

    # IPv4 first: many servers have no IPv6 connection.
    found.sort(key=lambda entry: entry[0] != socket.AF_INET)
    addresses = list(dict.fromkeys(entry[4][0] for entry in found))

    if not settings.ALLOW_PRIVATE_ADDRESSES:
        if not all(is_public(address) for address in addresses):
            raise ProbeError("PRIVATE")

    return addresses


@lru_cache
def _tls() -> ssl.SSLContext:
    return ssl.create_default_context()


def _connect(address: str, port: int, deadline: float) -> socket.socket:
    remaining = deadline - time.monotonic()
    if remaining <= 0:
        raise ProbeError("TIMEOUT")
    try:
        return socket.create_connection((address, port), timeout=remaining)
    except TimeoutError:
        raise ProbeError("TIMEOUT")
    except ConnectionRefusedError:
        raise ProbeError("REFUSED")
    except OSError:
        raise ProbeError("UNREACHABLE")


def _request(parts: SplitResult, deadline: float):
    """Returns the status code and the redirect target, if any."""
    is_https = parts.scheme == "https"
    port = parts.port or (443 if is_https else 80)
    addresses = resolve(parts.hostname, port)

    for i, address in enumerate(addresses[:2]):
        try:
            connected = _connect(address, port, deadline)
            break
        except ProbeError:
            if i == len(addresses[:2]) - 1:
                raise

    current = [connected]

    def give_up():
        # Timeouts of a socket start again with every byte. This one does not.
        try:
            current[0].shutdown(socket.SHUT_RDWR)
        except OSError:
            pass

    timer = threading.Timer(max(deadline - time.monotonic(), 0.01), give_up)
    timer.daemon = True
    timer.start()

    try:
        if is_https:
            current[0] = _tls().wrap_socket(
                connected,
                server_hostname=parts.hostname,
                do_handshake_on_connect=False
            )
            current[0].do_handshake()

        connection = http.client.HTTPConnection(parts.hostname, port)
        connection.sock = current[0]
        target = parts.path + (f"?{parts.query}" if parts.query else "")
        connection.putrequest(
            "GET", target, skip_host=True, skip_accept_encoding=True
        )
        connection.putheader("Host", parts.netloc)
        connection.putheader(
            "User-Agent", f"HealStack/1.0 (+{settings.ALLOWED_ORIGINS[0]})"
        )
        connection.putheader("Accept", "*/*")
        connection.putheader("Connection", "close")
        connection.endheaders()

        response = connection.getresponse()
        return response.status, response.getheader("Location")

    except ssl.SSLCertVerificationError:
        raise ProbeError("CERTIFICATE")
    except (OSError, http.client.HTTPException):
        raise ProbeError(
            "TIMEOUT" if time.monotonic() >= deadline - 0.05 else "CLOSED"
        )
    finally:
        timer.cancel()
        current[0].close()


def probe(url: str) -> ProbeResult:
    started = time.monotonic()
    deadline = started + TIME_LIMIT_SECONDS

    try:
        parts = parse_address(url)

        for _ in range(MAX_REDIRECTS + 1):
            status, location = _request(parts, deadline)

            if status not in (301, 302, 303, 307, 308) or not location:
                return ProbeResult(
                    problem="STATUS" if status >= 400 else None,
                    status_code=status,
                    response_ms=round((time.monotonic() - started) * 1000)
                )

            parts = parse_address(urljoin(parts.geturl(), location))

        return ProbeResult("REDIRECTS")

    except ProbeError as e:
        return ProbeResult(e.problem)
    except ValueError:
        # A redirect to something that can't be checked
        return ProbeResult("REDIRECTS")


def internet_works() -> bool:
    """Whether this server itself is online."""
    for address in ("1.1.1.1", "8.8.8.8"):
        try:
            socket.create_connection((address, 443), timeout=3).close()
            return True
        except OSError:
            pass
    return False
