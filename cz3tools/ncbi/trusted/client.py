"""HTTP client for NCBI E-utilities: fixed host, throttling, bounded retries.

Every request goes to ``https://eutils.ncbi.nlm.nih.gov/entrez/eutils/``; the
effects in ``effects.py`` choose only the endpoint name and typed parameters,
so no caller can redirect a request to another host.

NCBI allows 3 requests/second without an API key and 10/second with one
(https://www.ncbi.nlm.nih.gov/books/NBK25497/). The limiter here spaces every
physical request, including retries, within **this process only**; parallel
processes sharing one API key are not coordinated.

The transport, clock and sleep are injectable so tests never touch the network
or wait in real time.

>>> build_url("esearch.fcgi", {"db": "gene", "term": "TP53 human"}, Config())
'https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esearch.fcgi?db=gene&term=TP53+human&tool=clauz3-bioinf-tools'
"""

from __future__ import annotations

import os
import time
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

BASE_URL = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/"
ENDPOINTS = frozenset({"esearch.fcgi", "esummary.fcgi", "efetch.fcgi", "elink.fcgi"})
TOOL_NAME = "clauz3-bioinf-tools"
USER_AGENT = "clauz3-bioinf-tools/0.1 (ncbi)"
TIMEOUT_SECONDS = 30
MAX_RESPONSE_BYTES = 20_000_000
MAX_ATTEMPTS = 3
RETRY_STATUSES = frozenset({429, 500, 502, 503, 504})
MAX_RETRY_WAIT_SECONDS = 10.0

Transport = Callable[[str], tuple[int, Mapping[str, str], bytes]]


class NcbiError(RuntimeError):
    """NCBI rejected a request or returned a response we cannot trust."""


@dataclass(frozen=True)
class Config:
    """Optional caller identification; never passed by agent programs."""

    api_key: str | None = None
    email: str | None = None

    @classmethod
    def from_env(cls) -> Config:
        """Read ``NCBI_API_KEY`` and ``NCBI_EMAIL`` from the environment."""
        return cls(
            api_key=os.environ.get("NCBI_API_KEY") or None,
            email=os.environ.get("NCBI_EMAIL") or None,
        )

    @property
    def min_interval(self) -> float:
        """Seconds between requests: 0.34 without a key, 0.1 with one.

        >>> Config().min_interval, Config(api_key="k").min_interval
        (0.34, 0.1)
        """
        return 0.1 if self.api_key else 0.34


def build_url(endpoint: str, params: Mapping[str, str], config: Config) -> str:
    """Return the full request URL for ``endpoint`` with encoded ``params``."""
    if endpoint not in ENDPOINTS:
        raise ValueError(f"unknown E-utilities endpoint {endpoint!r}")
    query = dict(params)
    query["tool"] = TOOL_NAME
    if config.email:
        query["email"] = config.email
    if config.api_key:
        query["api_key"] = config.api_key
    return BASE_URL + endpoint + "?" + urlencode(query)


def urllib_transport(url: str) -> tuple[int, Mapping[str, str], bytes]:
    """Perform one GET and return ``(status, headers, body)``."""
    request = Request(url, headers={"User-Agent": USER_AGENT})  # noqa: S310
    try:
        with urlopen(request, timeout=TIMEOUT_SECONDS) as response:  # noqa: S310
            body = response.read(MAX_RESPONSE_BYTES + 1)
            return response.status, dict(response.headers), body
    except HTTPError as error:
        return error.code, dict(error.headers or {}), error.read(4096)


class Client:
    """Throttled E-utilities client; one shared instance per process."""

    def __init__(
        self,
        config: Config,
        transport: Transport = urllib_transport,
        clock: Callable[[], float] = time.monotonic,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        self.config = config
        self.transport = transport
        self.clock = clock
        self.sleep = sleep
        self._last_request: float | None = None

    def _throttle(self) -> None:
        if self._last_request is not None:
            wait = self._last_request + self.config.min_interval - self.clock()
            if wait > 0:
                self.sleep(wait)
        self._last_request = self.clock()

    def get(self, endpoint: str, params: Mapping[str, str]) -> bytes:
        """GET ``endpoint`` and return the body, retrying transient failures.

        At most ``MAX_ATTEMPTS`` physical requests are made. A ``Retry-After``
        header is honoured up to ``MAX_RETRY_WAIT_SECONDS``.
        """
        url = build_url(endpoint, params, self.config)
        status = 0
        for attempt in range(MAX_ATTEMPTS):
            self._throttle()
            status, headers, body = self.transport(url)
            if status == 200:
                if len(body) > MAX_RESPONSE_BYTES:
                    raise NcbiError(
                        f"{endpoint} response exceeds {MAX_RESPONSE_BYTES} bytes"
                    )
                return body
            if status not in RETRY_STATUSES or attempt == MAX_ATTEMPTS - 1:
                break
            self.sleep(_retry_wait(headers, attempt))
        raise NcbiError(f"{endpoint} failed with HTTP {status}")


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
    """Return the process-wide client, configured from the environment."""
    global _default
    if _default is None:
        _default = Client(Config.from_env())
    return _default
