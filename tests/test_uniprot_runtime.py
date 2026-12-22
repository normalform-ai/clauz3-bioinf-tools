"""Runtime tests for the UniProt layer: a fake transport, no network, no sleeping."""

from __future__ import annotations

import json
from collections.abc import Iterator
from typing import Any
from urllib.parse import parse_qs, urlsplit

import clauz3
import deal
import pytest

from cz3tools.uniprot.trusted import client as client_module
from cz3tools.uniprot.trusted import effects
from cz3tools.uniprot.trusted.client import Client, Response, UniProtError


class FakeUniProt:
    """Replays canned responses, recording requests, and fakes the clock."""

    def __init__(self) -> None:
        self.responses: list[Response] = []
        self.requests: list[tuple[str, bytes | None]] = []
        self.now = 100.0
        self.sleeps: list[float] = []

    def transport(self, url: str, data: bytes | None) -> Response:
        self.requests.append((url, data))
        return self.responses.pop(0)

    def clock(self) -> float:
        return self.now

    def sleep(self, seconds: float) -> None:
        self.sleeps.append(seconds)
        self.now += seconds

    def add(self, payload: object, status: int = 200, **headers: str) -> None:
        names = {k.replace("_", "-"): v for k, v in headers.items()}
        self.responses.append(Response(status, names, json.dumps(payload).encode()))

    def add_mapping(self, results: list[dict[str, str]], failed: list[str]) -> None:
        """Queue a submit, one running poll, one finished poll and the results."""
        self.add({"jobId": "abc123"})
        self.add({"jobStatus": "RUNNING"})
        self.add({"jobStatus": "FINISHED"}, status=303)
        page = {"results": results, "failedIds": failed}
        self.add(page, x_total_results=str(len(results)))

    def query(self, index: int = -1) -> dict[str, list[str]]:
        return parse_qs(urlsplit(self.requests[index][0]).query)


@pytest.fixture
def fake(monkeypatch: pytest.MonkeyPatch) -> Iterator[FakeUniProt]:
    server = FakeUniProt()
    client = Client(server.transport, server.clock, server.sleep)
    monkeypatch.setattr(client_module, "_default", client)
    yield server
    assert server.responses == []


class Protein(clauz3.Row):
    accession: str
    protein_name: str
    gene_name: str
    length: int


def entry(accession: str = "P04637", **changes: Any) -> dict[str, Any]:
    return {
        "entryType": "UniProtKB reviewed (Swiss-Prot)",
        "primaryAccession": accession,
        "organism": {"scientificName": "Homo sapiens", "taxonId": 9606},
        "proteinDescription": {
            "recommendedName": {"fullName": {"value": "Cellular tumor antigen p53"}}
        },
        "genes": [{"geneName": {"value": "TP53"}}],
        "sequence": {"value": "MEEPQ", "length": 5},
    } | changes


SEARCH = ("gene_exact", "TP53", 9606, "reviewed")


@pytest.mark.parametrize("field", effects.SEARCH_FIELDS)
def test_precondition_allowlist_matches_search_fields(
    field: str, fake: FakeUniProt
) -> None:
    value = {"ec": "2.7.11.1", "go": "GO:0005634"}.get(field, "x")
    fake.add({"results": []}, x_total_results="3")
    assert effects.search_count(field, value, 0, "any") == 3


@pytest.mark.parametrize("db", effects.EXTERNAL_IDS)
def test_precondition_allowlist_matches_external_ids(
    db: str, fake: FakeUniProt
) -> None:
    for source, target in [("UniProtKB_AC-ID", db), (db, "UniProtKB")]:
        fake.add_mapping([], ["X1"])
        [row] = effects.map_ids(source, target, ["X1"], 0, 1)
        assert not row.mapped


@pytest.mark.parametrize(
    ("call", "args"),
    [
        (effects.search_count, ("query", "TP53", 0, "any")),
        (effects.search_count, ("gene", "", 0, "any")),
        (effects.search_count, ("gene", "TP53", -1, "any")),
        (effects.search_count, ("gene", "TP53", 0, "yes")),
        (effects.search, (Protein, *SEARCH, 0)),
        (effects.search, (Protein, *SEARCH, 501)),
        (effects.map_ids, ("PDB", "Ensembl", ["1TUP"], 0, 10)),
        (effects.map_ids, ("PDB", "UniProtKB", [], 0, 10)),
        (effects.map_ids, ("PDB", "UniProtKB", ["1TUP"], 9606, 10)),
        (effects.map_ids, ("PDB", "UniProtKB", ["1TUP"], 0, 501)),
    ],
)
def test_preconditions_reject(call: Any, args: tuple[object, ...]) -> None:
    with pytest.raises(deal.PreContractError):
        call(*args)


def test_search_builds_fixed_url_and_rows(fake: FakeUniProt) -> None:
    fake.add({"results": [entry()]})
    [row] = effects.search(Protein, *SEARCH, 5)
    assert (row.accession, row.gene_name, row.length) == ("P04637", "TP53", 5)
    assert row.protein_name == "Cellular tumor antigen p53"
    url, data = fake.requests[0]
    assert url.startswith("https://rest.uniprot.org/uniprotkb/search?")
    assert data is None
    assert fake.query()["query"] == [
        'gene_exact:"TP53" AND organism_id:9606 AND reviewed:true'
    ]
    assert fake.query()["fields"] == [
        "accession,reviewed,organism_id,protein_name,gene_names,length"
    ]


def test_search_no_hits_is_empty(fake: FakeUniProt) -> None:
    fake.add({"results": []})
    assert effects.search(Protein, *SEARCH, 5) == []


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("gene", 'TP53" OR gene:"BRCA1'),
        ("gene", "TP53\\"),
        ("gene", "TP5*"),
        ("gene", "--"),
        ("gene", "a\nb"),
        ("ec", "2.7.11"),
        ("go", "nucleus"),
    ],
)
def test_search_refuses_values_before_any_request(
    field: str, value: str, fake: FakeUniProt
) -> None:
    with pytest.raises(UniProtError):
        effects.search_count(field, value, 0, "any")
    assert fake.requests == []


@pytest.mark.parametrize(
    ("entries", "message"),
    [
        ([entry(), entry()], "returned 2 entries"),
        ([entry(organism={"taxonId": 10090})], "another organism"),
        ([entry(entryType="UniProtKB unreviewed (TrEMBL)")], "not reviewed"),
        ([entry(sequence={"length": "5"})], "'length' is str, not int"),
    ],
)
def test_search_refuses_bad_pages(
    entries: list[dict[str, Any]], message: str, fake: FakeUniProt
) -> None:
    fake.add({"results": entries})
    with pytest.raises(UniProtError, match=message):
        effects.search(Protein, *SEARCH, 1)


def test_unknown_schema_field_is_refused_before_any_request(
    fake: FakeUniProt,
) -> None:
    class Bad(clauz3.Row):
        mass: int

    with pytest.raises(TypeError, match="Bad.mass is not one of"):
        effects.get_entry(Bad, "P04637")
    assert fake.requests == []


def test_get_entry_missing_names_are_empty(fake: FakeUniProt) -> None:
    fake.add(entry(genes=[], proteinDescription={}))
    [row] = effects.get_entry(Protein, "P04637")
    assert (row.gene_name, row.protein_name) == ("", "")
    assert fake.requests[0][0].startswith(
        "https://rest.uniprot.org/uniprotkb/P04637.json?"
    )


def test_get_entry_refuses_malformed_accession(fake: FakeUniProt) -> None:
    with pytest.raises(UniProtError, match="malformed accession"):
        effects.get_entry(Protein, "../search")
    assert fake.requests == []


@pytest.mark.parametrize(
    ("payload", "status", "message"),
    [
        ({"entryType": "Inactive", "mergeDemergeTo": ["P04637"]}, 303, "HTTP 303"),
        ({"messages": ["Resource not found"]}, 404, "Resource not found"),
        ({"messages": ["odd"]}, 200, "odd"),
        ({"entryType": "Inactive", "primaryAccession": "Q15086"}, 200, "is inactive"),
        (entry("P04637"), 200, "asked for Q15086"),
    ],
)
def test_get_entry_refuses_other_answers(
    payload: object, status: int, message: str, fake: FakeUniProt
) -> None:
    fake.add(payload, status=status)
    with pytest.raises(UniProtError, match=message):
        effects.get_entry(Protein, "Q15086")


def test_map_ids_submits_polls_and_reports_unmapped(fake: FakeUniProt) -> None:
    fake.add_mapping([{"from": "TP53", "to": "P04637"}], ["ZZZQ"])
    rows = effects.map_ids("Gene_Name", "UniProtKB", ["TP53", "ZZZQ"], 9606, 10)
    assert [(r.source_id, r.target_id, r.mapped) for r in rows] == [
        ("TP53", "P04637", True),
        ("ZZZQ", "", False),
    ]
    url, data = fake.requests[0]
    assert url == "https://rest.uniprot.org/idmapping/run"
    assert parse_qs((data or b"").decode()) == {
        "from": ["Gene_Name"],
        "to": ["UniProtKB"],
        "ids": ["TP53,ZZZQ"],
        "taxId": ["9606"],
    }
    assert [urlsplit(url).path for url, _ in fake.requests[1:]] == [
        "/idmapping/status/abc123",
        "/idmapping/status/abc123",
        "/idmapping/results/abc123",
    ]


@pytest.mark.parametrize(
    ("results", "message"),
    [
        ([{"from": "TP53", "to": "A"}, {"from": "TP53", "to": "B"}], "more than 1"),
        ([], "did not account for"),
        ([{"from": "BRCA1", "to": "P38398"}], "did not account for"),
    ],
)
def test_map_ids_refuses_bad_results(
    results: list[dict[str, str]], message: str, fake: FakeUniProt
) -> None:
    fake.add_mapping(results, [])
    with pytest.raises(UniProtError, match=message):
        effects.map_ids("Gene_Name", "UniProtKB", ["TP53"], 0, 1)


def test_map_ids_refuses_malformed_ids(fake: FakeUniProt) -> None:
    with pytest.raises(UniProtError, match="malformed id"):
        effects.map_ids("Gene_Name", "UniProtKB", ["TP53,BRCA1"], 0, 10)
    assert fake.requests == []


def test_map_ids_failed_job_raises(fake: FakeUniProt) -> None:
    fake.add({"jobId": "abc123"})
    fake.add({"jobStatus": "ERROR"})
    with pytest.raises(UniProtError, match="status is 'ERROR'"):
        effects.map_ids("Gene_Name", "UniProtKB", ["TP53"], 0, 10)


def test_map_ids_gives_up_polling(fake: FakeUniProt) -> None:
    fake.add({"jobId": "abc123"})
    for _ in range(effects.MAX_POLLS):
        fake.add({"jobStatus": "RUNNING"})
    with pytest.raises(UniProtError, match="did not finish in time"):
        effects.map_ids("Gene_Name", "UniProtKB", ["TP53"], 0, 10)


def test_requests_are_spaced(fake: FakeUniProt) -> None:
    for _ in range(3):
        fake.add({"results": []}, x_total_results="1")
        effects.search_count(*SEARCH)
    assert fake.sleeps == pytest.approx([0.34, 0.34])


def test_retry_honours_retry_after_then_gives_up(fake: FakeUniProt) -> None:
    fake.add({}, status=429, retry_after="2")
    fake.add({}, status=503)
    fake.add({}, status=503)
    with pytest.raises(UniProtError, match="HTTP 503"):
        effects.search_count(*SEARCH)
    assert len(fake.requests) == client_module.MAX_ATTEMPTS
    assert fake.sleeps[0] == 2.0


def test_client_error_is_not_retried(fake: FakeUniProt) -> None:
    fake.add({"messages": ["bad field"]}, status=400)
    with pytest.raises(UniProtError, match="HTTP 400: .*bad field"):
        effects.search_count(*SEARCH)
    assert len(fake.requests) == 1
