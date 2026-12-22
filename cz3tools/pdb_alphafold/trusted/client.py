"""HTTP client for RCSB PDB and AlphaFold DB: fixed hosts, bounded retries.

Effects choose only a method below and validated ids, so no caller can redirect
a request to another host; HTTP redirects are refused for the same reason.
None of the services needs an API key. Neither publishes a fixed rate limit
(RCSB answers 429 when overloaded), so every physical request, including
retries, is spaced by ``MIN_INTERVAL`` within this process only.

The transport, clock and sleep are injectable so tests never touch the network
or wait in real time.
"""

from __future__ import annotations

import json
import ssl
import time
from collections.abc import Callable, Mapping
from http.client import HTTPMessage
from typing import IO, Any
from urllib.error import HTTPError
from urllib.request import (
    HTTPRedirectHandler,
    HTTPSHandler,
    Request,
    build_opener,
)

import certifi

SEARCH_URL = "https://search.rcsb.org/rcsbsearch/v2/query"
DATA_URL = "https://data.rcsb.org/rest/v1/core/"
PREDICTION_URL = "https://alphafold.ebi.ac.uk/api/prediction/"
FILES_URL = "https://alphafold.ebi.ac.uk/files/"
USER_AGENT = "clauz3-bioinf-tools/0.1 (pdb_alphafold)"
TIMEOUT_SECONDS = 60
MIN_INTERVAL = 0.1
MAX_RESPONSE_BYTES = 100_000_000
MAX_ATTEMPTS = 3
RETRY_STATUSES = frozenset({429, 500, 502, 503, 504})
MAX_RETRY_WAIT_SECONDS = 10.0

# (url, JSON body to POST or None to GET) -> (status, headers, body)
Transport = Callable[[str, bytes | None], tuple[int, Mapping[str, str], bytes]]


class StructureError(RuntimeError):
    """A service rejected a request or returned a response we cannot trust."""


class _NoRedirect(HTTPRedirectHandler):
    def redirect_request(
        self,
        req: Request,
        fp: IO[bytes],
        code: int,
        msg: str,
        headers: HTTPMessage,
        newurl: str,
    ) -> None:
        """Refuse every redirect; urllib then raises the 3xx as an HTTPError."""


def _tls_context() -> ssl.SSLContext:
    """Verify against the system roots plus certifi's.

    RCSB's certificate chains to a 2022 SSL.com root that the OpenSSL bundle
    shipped with macOS lacks.
    """
    context = ssl.create_default_context()
    context.load_verify_locations(certifi.where())
    return context


def urllib_transport(
    url: str, payload: bytes | None
) -> tuple[int, Mapping[str, str], bytes]:
    """GET ``url``, or POST ``payload`` to it, and return the raw response."""
    headers = {"User-Agent": USER_AGENT}
    if payload is not None:
        headers["Content-Type"] = "application/json"
    request = Request(url, data=payload, headers=headers)  # noqa: S310
    opener = build_opener(_NoRedirect, HTTPSHandler(context=_tls_context()))
    try:
        with opener.open(request, timeout=TIMEOUT_SECONDS) as response:
            body = response.read(MAX_RESPONSE_BYTES + 1)
            return response.status, dict(response.headers), body
    except HTTPError as error:
        return error.code, dict(error.headers or {}), error.read(4096)


class Client:
    """Throttled client for the three services; one instance per process."""

    def __init__(
        self,
        transport: Transport = urllib_transport,
        clock: Callable[[], float] = time.monotonic,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        self.transport = transport
        self.clock = clock
        self.sleep = sleep
        self._last_request: float | None = None

    def search(self, request: Mapping[str, Any]) -> bytes:
        """POST a query built by ``parse.search_request`` to RCSB search."""
        return self._request(SEARCH_URL, json.dumps(request).encode())

    def core(self, path: str) -> bytes:
        """GET an RCSB data record, e.g. ``entry/4HHB``."""
        return self._request(DATA_URL + path)

    def prediction(self, accession: str) -> bytes:
        """GET AlphaFold DB prediction metadata for a UniProt accession."""
        return self._request(PREDICTION_URL + accession)

    def model_file(self, name: str) -> bytes:
        """GET one AlphaFold DB file by file name."""
        return self._request(FILES_URL + name)

    def _throttle(self) -> None:
        if self._last_request is not None:
            wait = self._last_request + MIN_INTERVAL - self.clock()
            if wait > 0:
                self.sleep(wait)
        self._last_request = self.clock()

    def _request(self, url: str, payload: bytes | None = None) -> bytes:
        """Return the body, making at most ``MAX_ATTEMPTS`` physical requests.

        RCSB search answers a query with no hits with 204 and an empty body.
        """
        status, detail = 0, ""
        for attempt in range(MAX_ATTEMPTS):
            self._throttle()
            status, headers, body = self.transport(url, payload)
            if status == 204:
                return b""
            if status == 200:
                _check_complete(url, headers, body)
                return body
            detail = body[:300].decode("utf-8", errors="replace")
            if status not in RETRY_STATUSES or attempt == MAX_ATTEMPTS - 1:
                break
            self.sleep(_retry_wait(headers, attempt))
        raise StructureError(f"{url} failed with HTTP {status}: {detail}")


def _check_complete(url: str, headers: Mapping[str, str], body: bytes) -> None:
    """Raise if ``body`` is oversized or shorter than its declared length.

    >>> _check_complete("u", {"Content-Length": "3"}, b"abc")
    >>> _check_complete("u", {"content-length": "9"}, b"abc")
    Traceback (most recent call last):
    ...
    cz3tools.pdb_alphafold.trusted.client.StructureError: u: got 3 of 9 bytes
    """
    if len(body) > MAX_RESPONSE_BYTES:
        raise StructureError(f"{url}: response exceeds {MAX_RESPONSE_BYTES} bytes")
    length = {k.lower(): v for k, v in headers.items()}.get("content-length")
    if length is not None and int(length) != len(body):
        raise StructureError(f"{url}: got {len(body)} of {length} bytes")


def _retry_wait(headers: Mapping[str, str], attempt: int) -> float:
    """Seconds to wait before retry ``attempt + 1``.

    >>> _retry_wait({}, 0), _retry_wait({}, 2), _retry_wait({"Retry-After": "3"}, 0)
    (1.0, 4.0, 3.0)
    >>> _retry_wait({"Retry-After": "600"}, 0)
    10.0
    """
    retry_after = headers.get("Retry-After", "")
    wait = float(retry_after) if retry_after.isdigit() else float(2**attempt)
    return min(wait, MAX_RETRY_WAIT_SECONDS)


_default: Client | None = None


def default_client() -> Client:
    """Return the process-wide client."""
    global _default
    if _default is None:
        _default = Client()
    return _default
