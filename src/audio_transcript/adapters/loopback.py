"""HTTP to the model server on this computer: direct, never redirected, with its session key."""

from __future__ import annotations

import urllib.request
from collections.abc import Iterator
from contextlib import contextmanager

_key: str | None = None


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *_args, **_values):
        return None


# An empty ProxyHandler ignores proxies of the environment and of the operating system.
_opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), _NoRedirect)


@contextmanager
def session_key(key: str) -> Iterator[None]:
    """Send ``key`` with every request of this process while its own server runs."""
    global _key
    previous, _key = _key, key
    try:
        yield
    finally:
        _key = previous


def open_local(request: urllib.request.Request | str, timeout: float):
    if isinstance(request, str):
        request = urllib.request.Request(request)
    if _key is not None:
        request.add_header("Authorization", f"Bearer {_key}")
    return _opener.open(request, timeout=timeout)
