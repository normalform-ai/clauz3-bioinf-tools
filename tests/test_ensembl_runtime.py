"""Runtime tests for the Ensembl layer: a fake transport, no network, no sleeping."""

from __future__ import annotations

import json
from collections.abc import Callable, Iterator, Mapping

import clauz3
import deal
import pytest

from cz3tools.ensembl.trusted import client as client_module
from cz3tools.ensembl.trusted import effects
from cz3tools.ensembl.trusted.client import Client, EnsemblError

HUMAN = "homo_sapiens"
BASE = "https://rest.ensembl.org/"


class FakeTransport:
    """Replays canned ``(status, headers, body)`` responses and records URLs."""

    def __init__(self) -> None:
        self.responses: list[tuple[int, Mapping[str, str], bytes]] = []
        self.urls: list[str] = []

    def __call__(self, url: str) -> tuple[int, Mapping[str, str], bytes]:
        self.urls.append(url)
        return self.responses.pop(0)

    def reply(self, payload: object) -> None:
        self.responses.append((200, {}, json.dumps(payload).encode()))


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
def transport(clock: FakeClock) -> Iterator[FakeTransport]:
    """Install a client whose transport and clock the test controls."""
    fake = FakeTransport()
    previous = client_module._default
    client_module._default = Client(fake, clock, clock.sleep)
    yield fake
    client_module._default = previous


class Gene(clauz3.Row):
    id: str
    display_name: str
    start: int


class Hit(clauz3.Row):
    transcript_id: str
    consequence_terms: str
    amino_acids: str
    sift_score: str
    most_severe_consequence: str


TP53 = {"id": "ENSG00000141510", "display_name": "TP53", "start": 7661779}


@pytest.mark.parametrize("species", effects.SPECIES)
def test_precondition_allowlist_matches_species(
    species: str, transport: FakeTransport
) -> None:
    transport.reply({**TP53, "species": species})
    assert len(effects.lookup_symbol(Gene, species, "TP53")) == 1


@pytest.mark.parametrize("seq_type", effects.SEQUENCE_TYPES)
def test_precondition_allowlist_matches_sequence_types(
    seq_type: str, transport: FakeTransport
) -> None:
    molecule = "protein" if seq_type == "protein" else "dna"
    transport.reply({"seq": "ACGT", "molecule": molecule})
    assert effects.sequence_id(HUMAN, "ENST1", seq_type, 4) == "ACGT"


@pytest.mark.parametrize("feature", effects.FEATURES)
def test_precondition_allowlist_matches_features(
    feature: str, transport: FakeTransport
) -> None:
    transport.reply([])
    assert effects.overlap_region(Gene, HUMAN, "17", 1, 2, feature, 5) == []


@pytest.mark.parametrize(
    ("call", "args"),
    [
        (effects.lookup_id, (Gene, "human", "ENSG00000141510")),
        (effects.lookup_id, (Gene, HUMAN, "")),
        (effects.lookup_symbol, (Gene, HUMAN, "")),
        (effects.sequence_id, (HUMAN, "ENST1", "fasta", 10)),
        (effects.sequence_id, (HUMAN, "ENST1", "cds", 0)),
        (effects.sequence_region, (HUMAN, "17", 0, 10, 1)),
        (effects.sequence_region, (HUMAN, "17", 10, 9, 1)),
        (effects.sequence_region, (HUMAN, "17", 1, 1_000_001, 1)),
        (effects.sequence_region, (HUMAN, "17", 1, 10, 0)),
        (effects.overlap_region, (Gene, HUMAN, "17", 1, 10, "genes", 5)),
        (effects.overlap_region, (Gene, HUMAN, "17", 1, 10, "gene", 5001)),
        (effects.vep_hgvs, (Hit, HUMAN, "", 5)),
        (effects.vep_region, (Hit, HUMAN, "17", 1, 10_001, "-", 5)),
    ],
)
def test_preconditions_reject(
    call: Callable[..., object], args: tuple[object, ...]
) -> None:
    with pytest.raises(deal.PreContractError):
        call(*args)


@pytest.mark.parametrize(
    ("call", "args"),
    [
        (effects.lookup_id, (Gene, HUMAN, "ENSG1/../../info")),
        (effects.lookup_symbol, (Gene, HUMAN, "..")),
        (effects.lookup_symbol, (Gene, HUMAN, "TP53\n")),
        (effects.sequence_region, (HUMAN, "17:1..5", 1, 10, 1)),
        (effects.vep_hgvs, (Hit, HUMAN, "patient 42", 5)),
        (effects.vep_region, (Hit, HUMAN, "17", 1, 1, "A/C", 5)),
    ],
)
def test_malformed_arguments_make_no_request(
    call: Callable[..., object], args: tuple[object, ...], transport: FakeTransport
) -> None:
    with pytest.raises(EnsemblError, match="malformed"):
        call(*args)
    assert transport.urls == []


def test_urls(transport: FakeTransport) -> None:
    transport.reply({**TP53, "species": HUMAN})
    effects.lookup_id(Gene, HUMAN, "ENSG00000141510")
    transport.reply({"id": "chromosome:GRCh38:17:5:8:-1", "seq": "ACGT"})
    effects.sequence_region(HUMAN, "17", 5, 8, -1)
    transport.reply([])
    effects.overlap_region(Gene, HUMAN, "17", 5, 8, "gene", 5)
    variant = {"transcript_consequences": [{"consequence_terms": ["x"]}]}
    transport.reply([{**variant, "most_severe_consequence": "x"}])
    effects.vep_region(Hit, HUMAN, "17", 9, 8, "TT", 5)
    assert transport.urls == [
        BASE + "lookup/id/ENSG00000141510?species=homo_sapiens",
        BASE + "sequence/region/homo_sapiens/17%3A5..8%3A-1",
        BASE + "overlap/region/homo_sapiens/17%3A5-8?feature=gene",
        BASE + "vep/homo_sapiens/region/17%3A9-8%3A1/TT",
    ]


def test_lookup_missing_optional_name_is_empty(transport: FakeTransport) -> None:
    transport.reply({"id": "ENSG1", "start": 1, "species": HUMAN})
    [gene] = effects.lookup_id(Gene, HUMAN, "ENSG1")
    assert gene.display_name == ""


@pytest.mark.parametrize(
    ("doc", "message"),
    [
        ({**TP53, "species": "mus_musculus"}, "answered for mus_musculus"),
        ({"id": "ENSG1", "species": HUMAN}, "no value for field 'start'"),
        ({**TP53, "start": "x", "species": HUMAN}, "is str, not int"),
        ({"error": "ID 'ENSG1' not found"}, "not found"),
        ([], "did not return a JSON dict"),
    ],
)
def test_lookup_refuses_bad_records(
    doc: object, message: str, transport: FakeTransport
) -> None:
    transport.reply(doc)
    with pytest.raises(EnsemblError, match=message):
        effects.lookup_id(Gene, HUMAN, "ENSG1")


def test_oversized_results_are_refused(transport: FakeTransport) -> None:
    transport.reply({"seq": "ACGTA", "molecule": "dna"})
    with pytest.raises(EnsemblError, match="more than max_length=4"):
        effects.sequence_id(HUMAN, "ENST1", "cds", 4)
    transport.reply([TP53, TP53])
    with pytest.raises(EnsemblError, match="more than max_results=1"):
        effects.overlap_region(Gene, HUMAN, "17", 5, 8, "gene", 1)


def test_clipped_region_is_refused(transport: FakeTransport) -> None:
    transport.reply({"id": "chromosome:GRCh38:17:5:7:1", "seq": "ACG"})
    with pytest.raises(EnsemblError, match="not the full region"):
        effects.sequence_region(HUMAN, "17", 5, 8, 1)


def test_vep_rows(transport: FakeTransport) -> None:
    missense = {
        "transcript_id": "ENST1",
        "consequence_terms": ["missense_variant", "splice_region_variant"],
        "amino_acids": "P/R",
        "sift_score": 0.14,
    }
    intron = {"transcript_id": "ENST2", "consequence_terms": ["intron_variant"]}
    variant = {
        "most_severe_consequence": "missense_variant",
        "transcript_consequences": [missense, intron],
    }
    transport.reply([variant])
    first, second = effects.vep_hgvs(Hit, HUMAN, "ENST1.1:c.215C>G", 5)
    assert first.consequence_terms == "missense_variant,splice_region_variant"
    assert (first.amino_acids, first.sift_score) == ("P/R", "0.14")
    assert (second.amino_acids, second.sift_score) == ("", "")
    assert second.most_severe_consequence == "missense_variant"


@pytest.mark.parametrize("payload", [[], [{}, {}], [{"id": "x"}]])
def test_vep_refuses_unusable_answers(
    payload: object, transport: FakeTransport
) -> None:
    transport.reply(payload)
    with pytest.raises(EnsemblError, match="vep"):
        effects.vep_hgvs(Hit, HUMAN, "ENST1.1:c.215C>G", 5)


def test_requests_are_spaced(transport: FakeTransport, clock: FakeClock) -> None:
    for _ in range(3):
        transport.reply([])
        effects.overlap_region(Gene, HUMAN, "17", 5, 8, "gene", 5)
    assert clock.sleeps == pytest.approx([0.07, 0.07])


def test_retry_honours_retry_after_then_gives_up(
    transport: FakeTransport, clock: FakeClock
) -> None:
    transport.responses.extend(
        [(429, {"Retry-After": "2.5"}, b""), (503, {}, b""), (503, {}, b"down")]
    )
    with pytest.raises(EnsemblError, match="HTTP 503: down"):
        effects.lookup_id(Gene, HUMAN, "ENSG1")
    assert len(transport.urls) == client_module.MAX_ATTEMPTS
    assert clock.sleeps[0] == 2.5


def test_client_error_is_not_retried(transport: FakeTransport) -> None:
    transport.responses.append((400, {}, b'{"error": "ID \'ENSG1\' not found"}'))
    with pytest.raises(EnsemblError, match="HTTP 400: ID 'ENSG1' not found"):
        effects.lookup_id(Gene, HUMAN, "ENSG1")
    assert len(transport.urls) == 1
