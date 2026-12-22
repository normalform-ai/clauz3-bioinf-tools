"""HTTP client for EBI services: fixed host and paths, throttling, retries.

Every request goes to ``https://www.ebi.ac.uk/`` at one of the path templates
in ``PATHS``. Effects choose a template by name and supply at most one
identifier, which is percent-encoded into a single path segment, so no caller
can redirect a request to another host or path.

Requests are spaced within **this process only**; InterPro answers bursts with
HTTP 429. None of these services needs an API key. The transport, clock and
sleep are injectable so tests never touch the network or wait in real time.

>>> build_url("chembl/target", "CHEMBL203", {})
'https://www.ebi.ac.uk/chembl/api/data/target/CHEMBL203.json'
>>> build_url("interpro/entry", "../x?y", {})
'https://www.ebi.ac.uk/interpro/api/entry/interpro/..%2Fx%3Fy/'
"""

from __future__ import annotations

import time
from collections.abc import Callable, Mapping
from urllib.error import HTTPError
from urllib.parse import quote, urlencode
from urllib.request import Request, urlopen

BASE_URL = "https://www.ebi.ac.uk/"
PATHS = {
    "quickgo/term": "QuickGO/services/ontology/go/terms/{id}",
    "quickgo/annotation": "QuickGO/services/annotation/search",
    "interpro/entry": "interpro/api/entry/interpro/{id}/",
    "interpro/protein": "interpro/api/entry/interpro/protein/uniprot/{id}/",
    "chembl/molecule": "chembl/api/data/molecule/{id}.json",
    "chembl/target": "chembl/api/data/target/{id}.json",
    "chembl/activity": "chembl/api/data/activity/{id}.json",
    "chembl/activities": "chembl/api/data/activity.json",
}
HEADERS = {
    "Accept": "application/json",
    "User-Agent": "clauz3-bioinf-tools/0.1 (ebi)",
}
MIN_INTERVAL_SECONDS = 0.34
TIMEOUT_SECONDS = 60
MAX_RESPONSE_BYTES = 20_000_000
MAX_ATTEMPTS = 3
RETRY_STATUSES = frozenset({429, 500, 502, 503, 504})
MAX_RETRY_WAIT_SECONDS = 10.0

Transport = Callable[[str], tuple[int, Mapping[str, str], bytes]]


class EbiError(RuntimeError):
    """An EBI service rejected a request or returned an untrustworthy response."""


def build_url(path: str, record_id: str, params: Mapping[str, str]) -> str:
    """Return the URL for path template ``path`` with encoded id and query."""
    url = BASE_URL + PATHS[path].format(id=quote(record_id, safe=":,"))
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
    """Throttled EBI client; one shared instance per process."""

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

    def get(self, path: str, record_id: str, params: Mapping[str, str]) -> bytes:
        """GET a path template and return the body, retrying transient failures.

        At most ``MAX_ATTEMPTS`` physical requests are made. A ``Retry-After``
        header is honoured up to ``MAX_RETRY_WAIT_SECONDS``. InterPro answers
        an identifier it has no data for with an empty 204, which raises.
        """
        url = build_url(path, record_id, params)
        for attempt in range(MAX_ATTEMPTS):
            self._throttle()
            status, headers, body = self.transport(url)
            if status not in RETRY_STATUSES or attempt == MAX_ATTEMPTS - 1:
                break
            self.sleep(_retry_wait(headers, attempt))
        if status in (204, 404):
            raise EbiError(f"{path} has no data for {record_id!r} (HTTP {status})")
        if status != 200:
            detail = body[:300].decode("utf-8", errors="replace")
            raise EbiError(f"{path} failed with HTTP {status}: {detail}")
        if len(body) > MAX_RESPONSE_BYTES:
            raise EbiError(f"{path} response exceeds {MAX_RESPONSE_BYTES} bytes")
        return body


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
