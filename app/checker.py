import ipaddress
import socket
import time
from urllib.parse import urlparse

import httpx


def is_public_url(url: str) -> bool:
    """Block localhost and private network addresses (an attack called SSRF)."""
    host = urlparse(url).hostname
    if not host:
        return False
    try:
        addresses = socket.getaddrinfo(host, None)
    except (socket.gaierror, UnicodeError):
        return False
    return all(ipaddress.ip_address(a[4][0]).is_global for a in addresses)


def check_url(url: str) -> dict:
    """Request a website once and describe what happened."""
    result = {"is_up": False, "status_code": None, "response_ms": None, "error": None}
    if not is_public_url(url):
        result["error"] = "Address is not public or cannot be found"
        return result
    start = time.perf_counter()
    try:
        # Redirects are not followed, so they cannot lead to a private address
        with httpx.stream("GET", url, timeout=10, follow_redirects=False) as response:
            result["status_code"] = response.status_code
            result["is_up"] = response.status_code < 400
        result["response_ms"] = round((time.perf_counter() - start) * 1000)
    except httpx.TimeoutException:
        result["error"] = "Timed out"
    except httpx.HTTPError as exc:
        result["error"] = type(exc).__name__
    return result
