"""Runtime tests for the structure layer: a fake transport, no network."""

from __future__ import annotations

import json
from collections.abc import Iterator, Mapping
from pathlib import Path
from typing import Any

import deal
import pytest

from cz3tools.pdb_alphafold.trusted import client as client_module
from cz3tools.pdb_alphafold.trusted import effects, parse
from cz3tools.pdb_alphafold.trusted.client import Client, StructureError

Response = tuple[int, Mapping[str, str], bytes]

ENTRY: dict[str, Any] = {
    "rcsb_id": "4HHB",
    "struct": {"title": "HAEMOGLOBIN"},
    "exptl": [{"method": "X-RAY DIFFRACTION"}, {"method": "NEUTRON DIFFRACTION"}],
    "rcsb_entry_info": {"resolution_combined": [2.1, 1.74], "polymer_entity_count": 2},
    "rcsb_accession_info": {"initial_release_date": "1984-07-17T00:00:00.000+00:00"},
}
ENTITY: dict[str, Any] = {
    "rcsb_id": "4HHB_1",
    "rcsb_polymer_entity": {"pdbx_description": "Hemoglobin subunit alpha"},
    "entity_poly": {
        "rcsb_entity_polymer_type": "Protein",
        "pdbx_seq_one_letter_code_can": "VLSP",
        "rcsb_sample_sequence_length": 4,
    },
    "rcsb_polymer_entity_container_identifiers": {
        "auth_asym_ids": ["A", "C"],
        "uniprot_ids": ["P69905"],
    },
    "rcsb_entity_source_organism": [{"ncbi_scientific_name": "Homo sapiens"}] * 2,
}
MODEL: dict[str, Any] = {
    "modelEntityId": "AF-P04637-F1",
    "latestVersion": 6,
    "uniprotAccession": "P04637",
    "gene": "TP53",
    "organismScientificName": "Homo sapiens",
    "sequenceStart": 1,
    "sequenceEnd": 393,
    "globalMetricValue": 75.06,
}


class FakeTransport:
    """Replays canned responses and records requests."""

    def __init__(self) -> None:
        self.responses: list[Response] = []
        self.requests: list[tuple[str, bytes | None]] = []

    def __call__(self, url: str, payload: bytes | None) -> Response:
        self.requests.append((url, payload))
        return self.responses.pop(0)

    def reply(self, payload: object) -> None:
        self.responses.append((200, {}, json.dumps(payload).encode()))

    def sent(self) -> Any:
        payload = self.requests[-1][1]
        assert payload is not None
        return json.loads(payload)


class FakeClock:
    def __init__(self) -> None:
        self.now = 100.0
        self.sleeps: list[float] = []

    def __call__(self) -> float:
        return self.now

    def sleep(self, seconds: float) -> None:
        self.sleeps.append(seconds)
        self.now += seconds


@pytest.fixture
def clock() -> FakeClock:
    return FakeClock()


@pytest.fixture
def fake(clock: FakeClock, monkeypatch: pytest.MonkeyPatch) -> Iterator[FakeTransport]:
    """Install a client whose transport and clock the test controls."""
    transport = FakeTransport()
    client = Client(transport, clock, clock.sleep)
    monkeypatch.setattr(client_module, "_default", client)
    yield transport


@pytest.mark.parametrize(
    ("call", "args"),
    [
        (effects.pdb_search_count, ("",)),
        (effects.pdb_search_count, ("a | b",)),
        (effects.pdb_search_text, ("hemoglobin -human", 5)),
        (effects.pdb_search_text, ('"hemoglobin"', 5)),
        (effects.pdb_search_text, ("hemoglob*", 5)),
        (effects.pdb_search_text, ("hemoglobin", 101)),
        (effects.pdb_search_uniprot, ("P04637", 0)),
        (effects.pdb_search_sequence, ("VLSP", 90, 5)),
        (effects.pdb_search_sequence, ("VLSPADKTNV", 0, 5)),
        (effects.alphafold_models, ("P04637", 0)),
        (effects.alphafold_download, ("AF-P04637-F1", 6, "png", "x")),
        (effects.alphafold_download, ("AF-P04637-F1", 6, "cif", "")),
        (effects.alphafold_download, ("AF-P04637-F1", 6, "cif", "a/../x")),
    ],
)
def test_preconditions_reject(
    call: Any, args: tuple[object, ...], fake: FakeTransport
) -> None:
    with pytest.raises(deal.PreContractError):
        call(*args)
    assert fake.requests == []


@pytest.mark.parametrize(
    ("call", "args"),
    [
        (effects.pdb_entry, ("4HHB/1",)),
        (effects.pdb_entry, ("4HHB\n",)),
        (effects.pdb_polymer_entity, ("4HHB",)),
        (effects.pdb_search_uniprot, ("P53_HUMAN", 5)),
        (effects.pdb_search_sequence, ("VLSPADKTNV>x", 90, 5)),
        (effects.alphafold_models, ("../P04637", 5)),
        (effects.alphafold_download, ("AF-P04637-F1/..", 6, "cif", "x")),
        (effects.alphafold_download, ("AF-P04637-F1", 0, "cif", "x")),
    ],
)
def test_malformed_ids_send_nothing(
    call: Any, args: tuple[object, ...], fake: FakeTransport
) -> None:
    with pytest.raises(StructureError, match="malformed|is not 1-99"):
        call(*args)
    assert fake.requests == []


def test_search_text(fake: FakeTransport) -> None:
    fake.reply({"total_count": 9, "result_set": [{"identifier": "4HHB"}]})
    assert effects.pdb_search_text("beta-lactamase", 5) == ["4HHB"]
    assert fake.requests[0][0] == "https://search.rcsb.org/rcsbsearch/v2/query"
    sent = fake.sent()
    assert sent["query"]["parameters"] == {"value": "beta-lactamase"}
    assert sent["request_options"]["paginate"] == {"start": 0, "rows": 5}


def test_search_count(fake: FakeTransport) -> None:
    fake.reply({"total_count": 9261, "result_set": [{"identifier": "4HHB"}]})
    assert effects.pdb_search_count("hemoglobin") == 9261


def test_search_no_hits_is_empty(fake: FakeTransport) -> None:
    fake.responses += [(204, {}, b"")] * 2
    assert effects.pdb_search_text("zzqx", 5) == []
    assert effects.pdb_search_count("zzqx") == 0


def test_search_uniprot_and_sequence_queries(fake: FakeTransport) -> None:
    fake.reply({"result_set": []})
    assert effects.pdb_search_uniprot("P04637", 5) == []
    values = [node["parameters"]["value"] for node in fake.sent()["query"]["nodes"]]
    assert values == ["P04637", "UniProt"]
    fake.reply({"result_set": [{"identifier": "1A00_1"}]})
    assert effects.pdb_search_sequence("VLSPADKTNV", 90, 5) == ["1A00_1"]
    assert fake.sent()["return_type"] == "polymer_entity"
    assert fake.sent()["query"]["parameters"]["identity_cutoff"] == 0.9


@pytest.mark.parametrize(
    ("payload", "message"),
    [
        ({"status": 400, "message": "bad query"}, "bad query"),
        ({"total_count": 1}, "no result_set"),
        ({"result_set": [{"identifier": "4HHB"}] * 6}, "6 hits for 5"),
        ({"result_set": [{"identifier": "AF_AFP69905F1"}]}, "malformed"),
    ],
)
def test_search_refuses_bad_responses(
    payload: object, message: str, fake: FakeTransport
) -> None:
    fake.reply(payload)
    with pytest.raises(StructureError, match=message):
        effects.pdb_search_text("hemoglobin", 5)


def test_pdb_entry(fake: FakeTransport) -> None:
    fake.reply(ENTRY)
    [entry] = effects.pdb_entry("4hhb")
    assert fake.requests == [("https://data.rcsb.org/rest/v1/core/entry/4hhb", None)]
    assert entry == parse.PdbEntry(
        pdb_id="4HHB",
        title="HAEMOGLOBIN",
        methods="X-RAY DIFFRACTION; NEUTRON DIFFRACTION",
        resolution_mA=1740,
        release_date="1984-07-17",
        polymer_entity_count=2,
    )


@pytest.mark.parametrize(
    ("change", "message"),
    [({"rcsb_id": "1ABC"}, "got 1ABC"), ({"struct": {}}, "no struct.title")],
)
def test_pdb_entry_refuses_bad_records(
    change: dict[str, object], message: str, fake: FakeTransport
) -> None:
    fake.reply({**ENTRY, **change})
    with pytest.raises(StructureError, match=message):
        effects.pdb_entry("4HHB")


def test_polymer_entity(fake: FakeTransport) -> None:
    fake.reply(ENTITY)
    [entity] = effects.pdb_polymer_entity("4HHB_1")
    assert fake.requests[0][0].endswith("/core/polymer_entity/4HHB/1")
    assert (entity.chains, entity.organisms) == ("A,C", "Homo sapiens")
    assert (entity.uniprot_accessions, entity.sequence_length) == ("P69905", 4)


def test_alphafold_models(fake: FakeTransport) -> None:
    fake.reply([MODEL, {**MODEL, "modelEntityId": "AF-P04637-9-F1", "gene": None}])
    first, second = effects.alphafold_models("P04637", 2)
    assert fake.requests[0][0] == "https://alphafold.ebi.ac.uk/api/prediction/P04637"
    assert (first.model_id, first.version) == ("AF-P04637-F1", 6)
    assert (first.mean_plddt_x100, second.gene) == (7506, "")


def test_alphafold_too_many_models_is_refused(fake: FakeTransport) -> None:
    fake.reply([MODEL, MODEL])
    with pytest.raises(StructureError, match="more than max_models=1"):
        effects.alphafold_models("P04637", 1)


@pytest.mark.parametrize(
    ("file_type", "name"),
    [
        ("cif", "model_v6.cif"),
        ("bcif", "model_v6.bcif"),
        ("pdb", "model_v6.pdb"),
        ("plddt", "confidence_v6.json"),
        ("pae", "predicted_aligned_error_v6.json"),
    ],
)
def test_download_writes_only_path(
    file_type: str, name: str, fake: FakeTransport, tmp_path: Path
) -> None:
    path = tmp_path / "results" / "out"
    fake.responses.append((200, {"Content-Length": "4"}, b"data"))
    assert effects.alphafold_download("AF-P04637-F1", 6, file_type, str(path)) == 4
    url = f"https://alphafold.ebi.ac.uk/files/AF-P04637-F1-{name}"
    assert fake.requests == [(url, None)]
    assert path.read_bytes() == b"data"
    assert [p for p in tmp_path.rglob("*") if p.is_file()] == [path]


@pytest.mark.parametrize(
    ("response", "message"),
    [
        ((404, {}, b"NoSuchKey"), "HTTP 404: NoSuchKey"),
        ((302, {"Location": "https://example.org"}, b""), "HTTP 302"),
        ((200, {"Content-Length": "9"}, b"data"), "got 4 of 9 bytes"),
        ((200, {}, b""), "is empty"),
    ],
)
def test_failed_download_writes_nothing(
    response: Response, message: str, fake: FakeTransport, tmp_path: Path
) -> None:
    fake.responses.append(response)
    with pytest.raises(StructureError, match=message):
        effects.alphafold_download("AF-P04637-F1", 6, "cif", str(tmp_path / "a" / "x"))
    assert list(tmp_path.iterdir()) == []
    assert len(fake.requests) == 1


def test_requests_are_spaced(fake: FakeTransport, clock: FakeClock) -> None:
    for _ in range(3):
        fake.reply(ENTRY)
        effects.pdb_entry("4HHB")
    assert clock.sleeps == pytest.approx([0.1, 0.1])


def test_retry_honours_retry_after_then_gives_up(
    fake: FakeTransport, clock: FakeClock
) -> None:
    fake.responses += [(429, {"Retry-After": "2"}, b""), (503, {}, b""), (503, {}, b"")]
    with pytest.raises(StructureError, match="HTTP 503"):
        effects.pdb_entry("4HHB")
    assert len(fake.requests) == client_module.MAX_ATTEMPTS
    assert clock.sleeps[0] == 2.0
