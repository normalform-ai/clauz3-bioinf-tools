"""Runtime tests for the EBI layer: a fake transport, no network, no sleeping."""

from __future__ import annotations

import inspect
import json
from collections.abc import Callable, Iterator, Mapping
from typing import Any
from urllib.parse import parse_qs, urlsplit

import deal
import pytest
from clauz3.events import performed

from cz3tools.ebi.trusted import client as client_module
from cz3tools.ebi.trusted import contracts, effects
from cz3tools.ebi.trusted.client import Client, EbiError

Response = tuple[int, Mapping[str, str], bytes]


class FakeEbi:
    """Replays canned responses; records URLs and sleeps on a fake clock."""

    def __init__(self) -> None:
        self.responses: list[Response] = []
        self.urls: list[str] = []
        self.sleeps: list[float] = []
        self.now = 100.0

    def add(self, payload: object, status: int = 200) -> None:
        self.responses.append((status, {}, json.dumps(payload).encode()))

    def transport(self, url: str) -> Response:
        self.urls.append(url)
        return self.responses.pop(0)

    def clock(self) -> float:
        return self.now

    def sleep(self, seconds: float) -> None:
        self.sleeps.append(seconds)
        self.now += seconds

    @property
    def path(self) -> str:
        return urlsplit(self.urls[-1]).path

    @property
    def query(self) -> dict[str, list[str]]:
        return parse_qs(urlsplit(self.urls[-1]).query)


@pytest.fixture
def ebi(monkeypatch: pytest.MonkeyPatch) -> Iterator[FakeEbi]:
    """Install a client whose transport and clock the test controls."""
    fake = FakeEbi()
    client = Client(fake.transport, fake.clock, fake.sleep)
    monkeypatch.setattr(client_module, "_default", client)
    yield fake
    assert all(url.startswith("https://www.ebi.ac.uk/") for url in fake.urls)


def go_term(go_id: str) -> dict[str, Any]:
    return {
        "id": go_id,
        "name": "a term",
        "aspect": "biological_process",
        "definition": {"text": "Defined.", "xrefs": []},
        "isObsolete": False,
    }


def annotation(**changes: object) -> dict[str, Any]:
    return {
        "geneProductId": "UniProtKB:P04637",
        "symbol": "TP53",
        "qualifier": "NOT|enables",
        "goId": "GO:0003677",
        "goName": "DNA binding",
        "goAspect": "molecular_function",
        "goEvidence": "IDA",
        "evidenceCode": "ECO:0000314",
        "reference": "PMID:1",
        "assignedBy": "UniProt",
        "taxonId": 9606,
        **changes,
    }


def protein_entry(*spans: tuple[int, int], protein: str = "p04637") -> dict[str, Any]:
    fragments = [{"start": s, "end": e, "dc-status": "CONTINUOUS"} for s, e in spans]
    return {
        "metadata": {"accession": "IPR011615", "name": "p53", "type": "domain"},
        "proteins": [
            {
                "accession": protein,
                "entry_protein_locations": [{"fragments": fragments}],
            }
        ],
    }


def activity(**changes: object) -> dict[str, Any]:
    return {
        "activity_id": 31863,
        "molecule_chembl_id": "CHEMBL25",
        "target_chembl_id": "CHEMBL203",
        "assay_chembl_id": "CHEMBL1",
        "document_chembl_id": "CHEMBL2",
        "assay_type": "B",
        "standard_type": "IC50",
        "standard_relation": "=",
        "standard_value": "41.0",
        "standard_units": "nM",
        "pchembl_value": None,
        "data_validity_comment": None,
        **changes,
    }


# --- Trust boundary: declarations that proofs rely on ---------------------


def test_every_effect_belongs_to_one_service_and_one_resource() -> None:
    """``only_services``/``only_resources`` forbid the unlisted events, so an
    effect outside both maps would escape them."""
    trusted = [
        f"{effects.__name__}.{name}"
        for name, value in vars(effects).items()
        if inspect.isfunction(value) and not name.startswith("_")
        if value.__module__ == effects.__name__
    ]
    assert len(trusted) == 10
    for name in trusted:
        [event] = performed(name)
        [service] = [k for k, c in contracts.SERVICES.items() if isinstance(event, c)]
        [resource] = [k for k, c in contracts.RESOURCES.items() if isinstance(event, c)]
        assert resource.startswith(service + "/")


@pytest.mark.parametrize("aspect", effects.ASPECTS)
def test_aspect_literals_agree(aspect: str, ebi: FakeEbi) -> None:
    ebi.add({"numberOfHits": 3, "results": []})
    ebi.add({"numberOfHits": 0, "results": []})
    assert effects.quickgo_annotation_count("P04637", aspect) == 3
    assert effects.quickgo_annotations("P04637", aspect, 5) == []
    assert ebi.query.get("aspect", ["any"]) == [aspect]


@pytest.mark.parametrize("standard_type", effects.STANDARD_TYPES)
def test_standard_type_literals_agree(standard_type: str, ebi: FakeEbi) -> None:
    ebi.add({"activities": [], "page_meta": {"total_count": 7}})
    ebi.add({"activities": [], "page_meta": {"total_count": 0}})
    assert effects.chembl_activity_count("target", "CHEMBL203", standard_type) == 7
    assert effects.chembl_activities("target", "CHEMBL203", standard_type, 5) == []
    assert ebi.query.get("standard_type", ["any"]) == [standard_type]


@pytest.mark.parametrize(
    ("call", "args"),
    [
        (effects.quickgo_terms, ([],)),
        (effects.quickgo_terms, (["GO:0006915"] * 26,)),
        (effects.quickgo_annotations, ("P04637", "function", 5)),
        (effects.quickgo_annotations, ("P04637", "any", 201)),
        (effects.interpro_protein_matches, ("P04637", 0)),
        (effects.chembl_activity, (0,)),
        (effects.chembl_activities, ("assay", "CHEMBL1", "any", 5)),
        (effects.chembl_activities, ("target", "CHEMBL1", "ic50", 5)),
        (effects.chembl_activities, ("target", "CHEMBL1", "any", 1001)),
    ],
)
def test_preconditions_reject(
    call: Callable[..., object], args: tuple[object, ...], ebi: FakeEbi
) -> None:
    with pytest.raises(deal.PreContractError):
        call(*args)
    assert ebi.urls == []


@pytest.mark.parametrize(
    ("call", "args"),
    [
        (effects.quickgo_terms, (["GO:0006915/children"],)),
        (effects.quickgo_terms, (["GO:0006915", "GO:0006915"],)),
        (effects.quickgo_annotations, ("P04637&taxonId=1", "any", 5)),
        (effects.quickgo_annotation_count, ("TP53", "any")),
        (effects.interpro_entry, ("PF00870",)),
        (effects.interpro_protein_matches, ("P04637/../..", 5)),
        (effects.chembl_molecule, ("25",)),
        (effects.chembl_target, ("CHEMBL203\n",)),
        (effects.chembl_activities, ("target", "CHEMBL203?x", "any", 5)),
    ],
)
def test_bad_ids_are_refused_before_any_request(
    call: Callable[..., object], args: tuple[object, ...], ebi: FakeEbi
) -> None:
    with pytest.raises(EbiError, match="malformed id|duplicate ids"):
        call(*args)
    assert ebi.urls == []


# --- QuickGO --------------------------------------------------------------


def test_terms_in_request_order(ebi: FakeEbi) -> None:
    ebi.add({"results": [go_term("GO:0008150"), go_term("GO:0006915")]})
    rows = effects.quickgo_terms(["GO:0006915", "GO:0008150"])
    assert [row.go_id for row in rows] == ["GO:0006915", "GO:0008150"]
    assert rows[0].definition == "Defined."
    assert ebi.path == "/QuickGO/services/ontology/go/terms/GO:0006915,GO:0008150"


def test_merged_term_is_refused(ebi: FakeEbi) -> None:
    ebi.add({"results": [go_term("GO:0006915")]})
    with pytest.raises(EbiError, match="unknown or merged GO ids: .'GO:0006917'"):
        effects.quickgo_terms(["GO:0006917"])


def test_annotations(ebi: FakeEbi) -> None:
    isoform = annotation(geneProductId="UniProtKB:P04637-2", reference=None)
    ebi.add({"numberOfHits": 9, "results": [annotation(), isoform]})
    rows = effects.quickgo_annotations("P04637", "molecular_function", 2)
    assert [(r.accession, r.reference) for r in rows] == [
        ("P04637", "PMID:1"),
        ("P04637-2", ""),
    ]
    assert rows[0].qualifier == "NOT|enables"
    assert ebi.query["geneProductId"] == ["P04637"]
    assert ebi.query["limit"] == ["2"]


@pytest.mark.parametrize(
    ("results", "message"),
    [
        ([annotation(geneProductId="UniProtKB:P00533")], "got a record for 'P00533'"),
        ([annotation(goAspect="biological_process")], "got a record for 'biolog"),
        ([annotation(), annotation()], "more than limit=1"),
        ([annotation(taxonId="9606")], "'taxonId' is str"),
        ([{"geneProductId": "UniProtKB:P04637"}], "no field 'goAspect'"),
        (["P04637"], "not a list of objects"),
    ],
)
def test_bad_annotations_are_refused(
    results: list[object], message: str, ebi: FakeEbi
) -> None:
    ebi.add({"results": results})
    with pytest.raises(EbiError, match=message):
        effects.quickgo_annotations("P04637", "molecular_function", 1)


# --- InterPro -------------------------------------------------------------


def test_interpro_entry(ebi: FakeEbi) -> None:
    metadata = {
        "accession": "IPR011615",
        "name": {"name": "p53, DNA-binding domain", "short": "p53_DNA-bd"},
        "type": "domain",
        "go_terms": None,
        "member_databases": {"cdd": {"cd08367": "x"}, "pfam": {"PF00870": "y"}},
    }
    ebi.add({"metadata": metadata})
    [entry] = effects.interpro_entry("IPR011615")
    assert (entry.go_ids, entry.signatures) == ("", "cd08367,PF00870")
    assert ebi.path == "/interpro/api/entry/interpro/IPR011615/"


def test_interpro_matches_one_row_per_fragment(ebi: FakeEbi) -> None:
    ebi.add({"next": None, "results": [protein_entry((97, 150), (160, 287))]})
    rows = effects.interpro_protein_matches("P04637", 2)
    assert [(r.start, r.end) for r in rows] == [(97, 150), (160, 287)]
    assert ebi.path == "/interpro/api/entry/interpro/protein/uniprot/P04637/"


@pytest.mark.parametrize(
    ("payload", "message"),
    [
        ({"next": None, "results": [protein_entry((1, 2), (3, 4))]}, "limit=1"),
        ({"next": "https://x", "results": []}, "only the first page"),
        (
            {"next": None, "results": [protein_entry((1, 2), protein="p00533")]},
            "got a record for 'P00533'",
        ),
    ],
)
def test_bad_interpro_matches_are_refused(
    payload: object, message: str, ebi: FakeEbi
) -> None:
    ebi.add(payload)
    with pytest.raises(EbiError, match=message):
        effects.interpro_protein_matches("P04637", 1)


# --- ChEMBL ---------------------------------------------------------------


def test_biologic_molecule_has_empty_structure(ebi: FakeEbi) -> None:
    ebi.add(
        {
            "molecule_chembl_id": "CHEMBL1201585",
            "pref_name": "TRASTUZUMAB",
            "molecule_type": "Antibody",
            "max_phase": "4.0",
            "molecule_properties": None,
            "molecule_structures": None,
        }
    )
    [row] = effects.chembl_molecule("CHEMBL1201585")
    assert (row.name, row.max_phase, row.smiles) == ("TRASTUZUMAB", "4.0", "")
    assert ebi.path == "/chembl/api/data/molecule/CHEMBL1201585.json"


def test_target_lists_component_accessions(ebi: FakeEbi) -> None:
    components = [{"accession": "P00533"}, {"accession": None}, {"accession": "P04626"}]
    ebi.add(
        {
            "target_chembl_id": "CHEMBL203",
            "pref_name": "EGFR/ERBB2",
            "target_type": "PROTEIN COMPLEX",
            "organism": "Homo sapiens",
            "target_components": components,
        }
    )
    [row] = effects.chembl_target("CHEMBL203")
    assert row.uniprot_accessions == "P00533,P04626"


def test_activity_by_id(ebi: FakeEbi) -> None:
    ebi.add(activity())
    [row] = effects.chembl_activity(31863)
    assert (row.standard_value, row.pchembl_value) == ("41.0", "")
    ebi.add(activity(activity_id=1))
    with pytest.raises(EbiError, match="requested '31863'"):
        effects.chembl_activity(31863)


@pytest.mark.parametrize("by", ["molecule", "target"])
def test_activities_filter(by: str, ebi: FakeEbi) -> None:
    chembl_id = {"molecule": "CHEMBL25", "target": "CHEMBL203"}[by]
    ebi.add({"activities": [activity()]})
    assert len(effects.chembl_activities(by, chembl_id, "IC50", 5)) == 1
    assert ebi.query == {
        f"{by}_chembl_id": [chembl_id],
        "standard_type": ["IC50"],
        "limit": ["5"],
    }


@pytest.mark.parametrize(
    "changes", [{"target_chembl_id": "CHEMBL9"}, {"standard_type": "Ki"}]
)
def test_ignored_filter_is_refused(changes: dict[str, str], ebi: FakeEbi) -> None:
    ebi.add({"activities": [activity(**changes)]})
    with pytest.raises(EbiError, match="got a record for"):
        effects.chembl_activities("target", "CHEMBL203", "IC50", 5)


# --- Client ---------------------------------------------------------------


@pytest.mark.parametrize(
    "envelope",
    [{"messages": ["bad"]}, {"detail": "bad"}, {"error_message": "bad"}],
)
def test_error_envelope_with_status_200_is_refused(
    envelope: object, ebi: FakeEbi
) -> None:
    ebi.add(envelope)
    with pytest.raises(EbiError, match="service error: .*bad"):
        effects.chembl_target("CHEMBL203")


@pytest.mark.parametrize("body", [b"<html>", b"[]", b"\xff"])
def test_non_json_object_is_refused(body: bytes, ebi: FakeEbi) -> None:
    ebi.responses.append((200, {}, body))
    with pytest.raises(EbiError, match="not"):
        effects.chembl_target("CHEMBL203")


def test_oversized_response_is_refused(
    ebi: FakeEbi, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(client_module, "MAX_RESPONSE_BYTES", 10)
    ebi.add({"padding": "x" * 20})
    with pytest.raises(EbiError, match="exceeds 10 bytes"):
        effects.chembl_target("CHEMBL203")


@pytest.mark.parametrize(
    ("status", "message"),
    [(204, "no data for"), (404, "no data for"), (400, "HTTP 400: .*bad id")],
)
def test_client_errors_are_not_retried(status: int, message: str, ebi: FakeEbi) -> None:
    ebi.add({"messages": ["bad id"]}, status)
    with pytest.raises(EbiError, match=message):
        effects.interpro_entry("IPR999999")
    assert len(ebi.urls) == 1


def test_retries_honour_retry_after_then_give_up(ebi: FakeEbi) -> None:
    ebi.responses = [(429, {"Retry-After": "2"}, b""), (503, {}, b""), (503, {}, b"")]
    with pytest.raises(EbiError, match="HTTP 503"):
        effects.interpro_entry("IPR011615")
    assert len(ebi.urls) == client_module.MAX_ATTEMPTS
    assert ebi.sleeps == [2.0, 2.0]


def test_requests_are_spaced(ebi: FakeEbi) -> None:
    for _ in range(3):
        ebi.add({"numberOfHits": 1})
        effects.quickgo_annotation_count("P04637", "any")
    assert ebi.sleeps == pytest.approx([0.34, 0.34])
