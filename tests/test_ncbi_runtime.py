"""Runtime tests for the NCBI layer: a fake transport, no network, no sleeping."""

from __future__ import annotations

import json
from collections.abc import Iterator, Mapping
from urllib.parse import parse_qs, urlsplit

import clauz3
import deal
import pytest

from cz3tools.ncbi.trusted import client as client_module
from cz3tools.ncbi.trusted import effects
from cz3tools.ncbi.trusted.client import Client, Config, NcbiError


class FakeTransport:
    """Replays canned ``(status, headers, body)`` responses and records URLs."""

    def __init__(self, *responses: tuple[int, Mapping[str, str], bytes]) -> None:
        self.responses = list(responses)
        self.urls: list[str] = []

    def __call__(self, url: str) -> tuple[int, Mapping[str, str], bytes]:
        self.urls.append(url)
        return self.responses.pop(0)

    def query(self, index: int = -1) -> dict[str, list[str]]:
        return parse_qs(urlsplit(self.urls[index]).query)


class FakeClock:
    def __init__(self) -> None:
        self.now = 100.0
        self.sleeps: list[float] = []

    def __call__(self) -> float:
        return self.now

    def sleep(self, seconds: float) -> None:
        self.sleeps.append(seconds)
        self.now += seconds


def ok(payload: object) -> tuple[int, Mapping[str, str], bytes]:
    return 200, {}, json.dumps(payload).encode()


@pytest.fixture
def fake() -> Iterator[tuple[FakeTransport, FakeClock]]:
    """Install a client whose transport and clock the test controls."""
    transport = FakeTransport()
    clock = FakeClock()
    previous = client_module._default
    client_module._default = Client(Config(), transport, clock, clock.sleep)
    yield transport, clock
    client_module._default = previous


class Gene(clauz3.Row):
    uid: str
    name: str
    geneweight: int


@pytest.mark.parametrize("db", effects.DATABASES)
def test_precondition_allowlist_matches_databases(
    db: str, fake: tuple[FakeTransport, FakeClock]
) -> None:
    """Every runtime database passes the inlined precondition literal."""
    transport, _ = fake
    transport.responses.append(ok({"esearchresult": {"count": "3", "idlist": []}}))
    assert effects.esearch_count(db, "x") == 3


@pytest.mark.parametrize(
    ("call", "args"),
    [
        (effects.esearch, ("genes", "TP53", 5)),
        (effects.esearch, ("gene", "", 5)),
        (effects.esearch, ("gene", "TP53", 0)),
        (effects.esearch, ("gene", "TP53", 501)),
        (effects.esummary, (Gene, "gene", [])),
        (effects.efetch, ("nuccore", ["NM_000546.6"], "fastq", "text")),
        (effects.elink, ("gene", "pubmed", "protein_pubmed", "7157", 10)),
    ],
)
def test_preconditions_reject(call: object, args: tuple[object, ...]) -> None:
    with pytest.raises(deal.PreContractError):
        call(*args)  # type: ignore[operator]


def test_esearch_builds_fixed_url(fake: tuple[FakeTransport, FakeClock]) -> None:
    transport, _ = fake
    transport.responses.append(
        ok({"esearchresult": {"count": "2", "idlist": ["7157", "672"]}})
    )
    assert effects.esearch("gene", "TP53[sym] & human", 5) == ["7157", "672"]
    assert transport.urls[0].startswith(
        "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esearch.fcgi?"
    )
    assert transport.query()["term"] == ["TP53[sym] & human"]
    assert transport.query()["tool"] == ["clauz3-bioinf-tools"]
    assert "api_key" not in transport.query()


def test_esearch_refuses_broadened_query(
    fake: tuple[FakeTransport, FakeClock],
) -> None:
    transport, _ = fake
    transport.responses.append(
        ok(
            {
                "esearchresult": {
                    "count": "12703",
                    "idlist": ["7157"],
                    "errorlist": {"phrasesnotfound": ["zzqx"], "fieldsnotfound": []},
                }
            }
        )
    )
    with pytest.raises(NcbiError, match="not run the query as submitted"):
        effects.esearch("gene", "TP53 zzqx", 5)


def test_esearch_zero_hits_is_not_an_error(
    fake: tuple[FakeTransport, FakeClock],
) -> None:
    transport, _ = fake
    transport.responses.append(
        ok(
            {
                "esearchresult": {
                    "count": "0",
                    "idlist": [],
                    "warninglist": {"outputmessages": ["No items found."]},
                }
            }
        )
    )
    assert effects.esearch("gene", "cystic fibrosis AND 1500[dp]", 5) == []


def test_esummary_projects_rows_in_request_order(
    fake: tuple[FakeTransport, FakeClock],
) -> None:
    transport, _ = fake
    transport.responses.append(
        ok(
            {
                "result": {
                    "uids": ["672", "7157"],
                    "7157": {"uid": "7157", "name": "TP53", "geneweight": 50},
                    "672": {"uid": "672", "name": "BRCA1", "geneweight": "40"},
                }
            }
        )
    )
    rows = effects.esummary(Gene, "gene", ["7157", "672"])
    assert [(r.uid, r.name, r.geneweight) for r in rows] == [
        ("7157", "TP53", 50),
        ("672", "BRCA1", 40),
    ]
    assert transport.query()["id"] == ["7157,672"]


@pytest.mark.parametrize(
    ("doc", "message"),
    [
        ({"uid": "1", "error": "cannot get document summary"}, "esummary id 1"),
        ({"uid": "1", "name": "X"}, "no field 'geneweight'"),
        ({"uid": "1", "name": ["X"], "geneweight": 1}, "is list, not str"),
    ],
)
def test_esummary_refuses_bad_records(
    doc: dict[str, object], message: str, fake: tuple[FakeTransport, FakeClock]
) -> None:
    transport, _ = fake
    transport.responses.append(ok({"result": {"uids": ["1"], "1": doc}}))
    with pytest.raises(NcbiError, match=message):
        effects.esummary(Gene, "gene", ["1"])


def test_esummary_refuses_malformed_ids_before_any_request(
    fake: tuple[FakeTransport, FakeClock],
) -> None:
    transport, _ = fake
    with pytest.raises(NcbiError, match="malformed id"):
        effects.esummary(Gene, "gene", ["1&db=pubmed"])
    assert transport.urls == []


def test_efetch_returns_text(fake: tuple[FakeTransport, FakeClock]) -> None:
    transport, _ = fake
    transport.responses.append((200, {}, b">NM_000546.6 TP53\nACGT\n"))
    text = effects.efetch("nuccore", ["NM_000546.6"], "fasta", "text")
    assert text.startswith(">NM_000546.6")


def test_elink_checks_target_database(fake: tuple[FakeTransport, FakeClock]) -> None:
    transport, _ = fake
    linkset = {"dbto": "pmc", "linkname": "gene_pubmed", "links": ["1"]}
    transport.responses.append(ok({"linksets": [{"linksetdbs": [linkset]}]}))
    with pytest.raises(NcbiError, match="targets pmc"):
        effects.elink("gene", "pubmed", "gene_pubmed", "7157", 10)


def test_elink_no_links_is_empty(fake: tuple[FakeTransport, FakeClock]) -> None:
    transport, _ = fake
    transport.responses.append(ok({"linksets": [{"dbfrom": "gene", "ids": ["1"]}]}))
    assert effects.elink("gene", "pubmed", "gene_pubmed", "1", 10) == []


def test_requests_are_spaced(fake: tuple[FakeTransport, FakeClock]) -> None:
    transport, clock = fake
    for _ in range(3):
        transport.responses.append(ok({"esearchresult": {"count": "1", "idlist": []}}))
        effects.esearch_count("gene", "TP53")
    assert clock.sleeps == pytest.approx([0.34, 0.34])


def test_retry_honours_retry_after_then_gives_up(
    fake: tuple[FakeTransport, FakeClock],
) -> None:
    transport, clock = fake
    transport.responses.extend(
        [(429, {"Retry-After": "2"}, b""), (503, {}, b""), (503, {}, b"")]
    )
    with pytest.raises(NcbiError, match="HTTP 503"):
        effects.esearch_count("gene", "TP53")
    assert len(transport.urls) == client_module.MAX_ATTEMPTS
    assert clock.sleeps[0] == 2.0


def test_client_error_is_not_retried(fake: tuple[FakeTransport, FakeClock]) -> None:
    transport, _ = fake
    transport.responses.append((400, {}, b"bad request"))
    with pytest.raises(NcbiError, match="HTTP 400"):
        effects.esearch_count("gene", "TP53")
    assert len(transport.urls) == 1


def test_api_key_from_config_speeds_up_and_is_sent() -> None:
    transport = FakeTransport(ok({"esearchresult": {"count": "1", "idlist": []}}))
    config = Config(api_key="secret", email="me@example.org")
    client = Client(config, transport, FakeClock(), FakeClock().sleep)
    client.get("esearch.fcgi", {"db": "gene", "term": "x"})
    assert transport.query()["api_key"] == ["secret"]
    assert transport.query()["email"] == ["me@example.org"]
    assert config.min_interval == 0.1
