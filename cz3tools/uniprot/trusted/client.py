"""HTTP client for the UniProt REST API: fixed host, throttling, bounded retries.

Every request goes to ``https://rest.uniprot.org/``. Effects choose a path from
fixed templates and validated ids, and redirects are not followed, so no caller
or response can send a request to another host. UniProt needs no API key.

The limiter spaces every physical request, including retries and job polls,
within **this process only**. The transport, clock and sleep are injectable so
tests never touch the network or wait in real time.

>>> build_url("uniprotkb/search", {"query": 'gene:"TP53"', "size": "5"})
'https://rest.uniprot.org/uniprotkb/search?query=gene%3A%22TP53%22&size=5'
>>> build_url("idmapping/run", {})
'https://rest.uniprot.org/idmapping/run'
"""

from __future__ import annotations

import re
import time
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from email.message import Message
from http.client import HTTPMessage
from typing import IO
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import HTTPRedirectHandler, Request, build_opener

BASE_URL = "https://rest.uniprot.org/"
PATH_PATTERN = re.compile(
    r"uniprotkb/(search|[A-Z0-9]+(-[0-9]+)?\.json)"
    r"|idmapping/(run|(status|results)/[A-Za-z0-9]+)"
)
USER_AGENT = "clauz3-bioinf-tools/0.1 (uniprot)"
TIMEOUT_SECONDS = 60
MAX_RESPONSE_BYTES = 20_000_000
MAX_ATTEMPTS = 3
MIN_INTERVAL_SECONDS = 0.34
RETRY_STATUSES = frozenset({429, 500, 502, 503, 504})
MAX_RETRY_WAIT_SECONDS = 10.0


class UniProtError(RuntimeError):
    """UniProt rejected a request or returned a response we cannot trust."""


@dataclass(frozen=True)
class Response:
    """One HTTP response; ``headers`` keys are lower case."""

    status: int
    headers: Mapping[str, str]
    body: bytes


Transport = Callable[[str, bytes | None], Response]


def build_url(path: str, params: Mapping[str, str]) -> str:
    """Return the full request URL for ``path`` with encoded ``params``.

    >>> build_url("../elsewhere", {})
    Traceback (most recent call last):
    ...
    ValueError: unknown UniProt path '../elsewhere'
    """
    if not PATH_PATTERN.fullmatch(path):
        raise ValueError(f"unknown UniProt path {path!r}")
    return BASE_URL + path + ("?" + urlencode(params) if params else "")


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
        """Surface every redirect as an ``HTTPError`` instead of following it."""


def urllib_transport(url: str, data: bytes | None) -> Response:
    """Perform one GET, or a form POST when ``data`` is given."""
    request = Request(url, data=data, headers={"User-Agent": USER_AGENT})  # noqa: S310
    try:
        with build_opener(_NoRedirect).open(
            request, timeout=TIMEOUT_SECONDS
        ) as response:
            body = response.read(MAX_RESPONSE_BYTES + 1)
            return Response(response.status, _lower(response.headers), body)
    except HTTPError as error:
        return Response(error.code, _lower(error.headers), error.read(4096))


def _lower(headers: Message) -> dict[str, str]:
    return {name.lower(): value for name, value in headers.items()}


class Client:
    """Throttled UniProt client; one shared instance per process."""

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
        self, path: str, params: Mapping[str, str], accept: tuple[int, ...] = (200,)
    ) -> Response:
        """GET ``path``; raise unless the final status is in ``accept``."""
        return self._send(path, build_url(path, params), None, accept)

    def post(self, path: str, form: Mapping[str, str]) -> Response:
        """POST ``form`` to ``path``; raise unless the final status is 200."""
        return self._send(path, build_url(path, {}), urlencode(form).encode(), (200,))

    def _send(
        self, path: str, url: str, data: bytes | None, accept: tuple[int, ...]
    ) -> Response:
        """Make at most ``MAX_ATTEMPTS`` requests, retrying transient failures."""
        for attempt in range(MAX_ATTEMPTS):
            self._throttle()
            response = self.transport(url, data)
            if response.status not in RETRY_STATUSES or attempt == MAX_ATTEMPTS - 1:
                break
            self.sleep(_retry_wait(response.headers, attempt))
        if response.status not in accept:
            detail = response.body[:300].decode("utf-8", errors="replace")
            raise UniProtError(f"{path} failed with HTTP {response.status}: {detail}")
        if len(response.body) > MAX_RESPONSE_BYTES:
            raise UniProtError(f"{path} response exceeds {MAX_RESPONSE_BYTES} bytes")
        return response


def _retry_wait(headers: Mapping[str, str], attempt: int) -> float:
    """Seconds to wait before retry ``attempt + 1``.

    >>> _retry_wait({}, 0), _retry_wait({}, 2), _retry_wait({"retry-after": "3"}, 0)
    (1.0, 4.0, 3.0)
    >>> _retry_wait({"retry-after": "600"}, 0)
    10.0
    """
    retry_after = headers.get("retry-after", "")
    wait = float(retry_after) if retry_after.isdigit() else float(2**attempt)
    return min(wait, MAX_RETRY_WAIT_SECONDS)


_default: Client | None = None


def default_client() -> Client:
    """Return the process-wide client."""
    global _default
    if _default is None:
        _default = Client()
    return _default
