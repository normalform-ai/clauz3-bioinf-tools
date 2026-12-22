"""HTTP client for Ensembl REST: fixed host, throttling, bounded retries.

Every request goes to ``https://rest.ensembl.org/``; the effects in
``effects.py`` choose only an endpoint name and typed values, and every path
value is percent-encoded, so no caller can redirect a request or add path
segments. The service is anonymous: there is no API key to configure.

Ensembl allows 15 requests/second and 55,000 per hour
(https://github.com/Ensembl/ensembl-rest/wiki/Rate-Limits). The limiter here
spaces every physical request, including retries, within **this process only**.

The transport, clock and sleep are injectable so tests never touch the network
or wait in real time.

>>> build_url("lookup_symbol", ["homo_sapiens", "BRCA2"], {})
'https://rest.ensembl.org/lookup/symbol/homo_sapiens/BRCA2'
>>> build_url("vep_hgvs", ["homo_sapiens", "ENST00000269305.9:c.215C>G"], {})
'https://rest.ensembl.org/vep/homo_sapiens/hgvs/ENST00000269305.9%3Ac.215C%3EG'
"""

from __future__ import annotations

import json
import re
import time
from collections.abc import Callable, Mapping, Sequence
from urllib.error import HTTPError
from urllib.parse import quote, urlencode
from urllib.request import Request, urlopen

BASE_URL = "https://rest.ensembl.org/"
ENDPOINTS = {
    "lookup_id": "lookup/id/{}",
    "lookup_symbol": "lookup/symbol/{}/{}",
    "sequence_id": "sequence/id/{}",
    "sequence_region": "sequence/region/{}/{}",
    "overlap_region": "overlap/region/{}/{}",
    "vep_hgvs": "vep/{}/hgvs/{}",
    "vep_region": "vep/{}/region/{}/{}",
}
HEADERS = {
    "User-Agent": "clauz3-bioinf-tools/0.1 (ensembl)",
    "Accept": "application/json",
}
TIMEOUT_SECONDS = 60
MAX_RESPONSE_BYTES = 20_000_000
MAX_ATTEMPTS = 3
MIN_INTERVAL_SECONDS = 0.07
RETRY_STATUSES = frozenset({429, 500, 502, 503, 504})
MAX_RETRY_WAIT_SECONDS = 10.0

Transport = Callable[[str], tuple[int, Mapping[str, str], bytes]]


class EnsemblError(RuntimeError):
    """Ensembl rejected a request or returned a response we cannot trust."""


def build_url(endpoint: str, path: Sequence[str], params: Mapping[str, str]) -> str:
    """Return the request URL for ``endpoint`` with every value encoded."""
    url = BASE_URL + ENDPOINTS[endpoint].format(*(quote(p, safe="") for p in path))
    return url + "?" + urlencode(params) if params else url


def urllib_transport(url: str) -> tuple[int, Mapping[str, str], bytes]:
    """Perform one GET and return ``(status, headers, body)``."""
    request = Request(url, headers=HEADERS)  # noqa: S310
    try:
        with urlopen(request, timeout=TIMEOUT_SECONDS) as response:  # noqa: S310
            body = response.read(MAX_RESPONSE_BYTES + 1)
            return response.status, dict(response.headers), body
    except HTTPError as error:
        return error.code, dict(error.headers or {}), error.read(4096)


class Client:
    """Throttled Ensembl REST client; one shared instance per process."""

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

    def _throttle(self) -> None:
        if self._last_request is not None:
            wait = self._last_request + MIN_INTERVAL_SECONDS - self.clock()
            if wait > 0:
                self.sleep(wait)
        self._last_request = self.clock()

    def get(
        self, endpoint: str, path: Sequence[str], params: Mapping[str, str]
    ) -> bytes:
        """GET ``endpoint`` and return the body, retrying transient failures.

        At most ``MAX_ATTEMPTS`` physical requests are made. A ``Retry-After``
        header is honoured up to ``MAX_RETRY_WAIT_SECONDS``.
        """
        url = build_url(endpoint, path, params)
        for attempt in range(MAX_ATTEMPTS):
            self._throttle()
            status, headers, body = self.transport(url)
            if status == 200:
                if len(body) > MAX_RESPONSE_BYTES:
                    raise EnsemblError(
                        f"{endpoint} response exceeds {MAX_RESPONSE_BYTES} bytes"
                    )
                return body
            if status not in RETRY_STATUSES or attempt == MAX_ATTEMPTS - 1:
                break
            self.sleep(_retry_wait(headers, attempt))
        raise EnsemblError(
            f"{endpoint} failed with HTTP {status}: {_error_detail(body)}"
        )


def _error_detail(body: bytes) -> str:
    """Return Ensembl's own error message, or the start of a non-JSON body.

    >>> _error_detail(b'{"error": "ID not found"}'), _error_detail(b"<html>")
    ('ID not found', '<html>')
    """
    text = body.decode("utf-8", errors="replace")
    if text.startswith("{") and text.endswith("}"):
        return str(json.loads(text).get("error", text))
    return text[:200]


def _retry_wait(headers: Mapping[str, str], attempt: int) -> float:
    """Seconds to wait before retry ``attempt + 1``.

    Ensembl sends fractional ``Retry-After`` values.

    >>> _retry_wait({}, 0), _retry_wait({}, 2), _retry_wait({"Retry-After": "0.5"}, 0)
    (1.0, 4.0, 0.5)
    >>> _retry_wait({"retry-after": "600"}, 0)
    10.0
    """
    value = {k.lower(): v for k, v in headers.items()}.get("retry-after", "")
    numeric = re.fullmatch(r"[0-9]+(\.[0-9]+)?", value)
    return min(float(value) if numeric else float(2**attempt), MAX_RETRY_WAIT_SECONDS)


_default: Client | None = None


def default_client() -> Client:
    """Return the process-wide client."""
    global _default
    if _default is None:
        _default = Client()
    return _default
