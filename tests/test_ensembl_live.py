"""Live smoke tests against Ensembl; run with ``just live``."""

import clauz3
import pytest

from cz3tools.ensembl.trusted.client import EnsemblError
from cz3tools.ensembl.trusted.effects import (
    SPECIES,
    lookup_id,
    lookup_symbol,
    overlap_region,
    sequence_id,
    sequence_region,
    vep_hgvs,
    vep_region,
)

pytestmark = pytest.mark.live


class Gene(clauz3.Row):
    id: str
    biotype: str
    seq_region_name: str


class Consequence(clauz3.Row):
    transcript_id: str
    gene_symbol: str
    consequence_terms: str
    amino_acids: str


def test_lookup_by_symbol_and_id() -> None:
    [by_symbol] = lookup_symbol(Gene, "homo_sapiens", "TP53")
    assert (by_symbol.id, by_symbol.seq_region_name) == ("ENSG00000141510", "17")
    assert lookup_id(Gene, "homo_sapiens", by_symbol.id) == [by_symbol]


def test_sequences() -> None:
    protein = sequence_id("homo_sapiens", "ENST00000269305", "protein", 1000)
    assert protein.startswith("MEEPQSDPSV")
    dna = sequence_region("homo_sapiens", "17", 7676000, 7676050, 1)
    assert dna.startswith("AGTCACAGAC")


def test_overlap() -> None:
    genes = overlap_region(Gene, "homo_sapiens", "17", 7676000, 7676100, "gene", 10)
    assert "ENSG00000141510" in [gene.id for gene in genes]


def test_vep_by_hgvs_and_region_agree() -> None:
    hgvs = "ENST00000269305.9:c.215C>G"
    by_hgvs = vep_hgvs(Consequence, "homo_sapiens", hgvs, 500)
    by_region = vep_region(
        Consequence, "homo_sapiens", "17", 7676154, 7676154, "C", 500
    )
    for rows in (by_hgvs, by_region):
        [hit] = [row for row in rows if row.transcript_id == "ENST00000269305"]
        assert (hit.gene_symbol, hit.amino_acids) == ("TP53", "P/R")
        assert hit.consequence_terms == "missense_variant"


@pytest.mark.parametrize("species", SPECIES)
def test_every_species_is_served(species: str) -> None:
    """An unknown symbol is reported as such, not as an unknown species."""
    with pytest.raises(EnsemblError, match="No valid lookup found for symbol"):
        lookup_symbol(Gene, species, "zzqxnonsense")


def test_refusals() -> None:
    with pytest.raises(EnsemblError, match="not found"):
        lookup_id(Gene, "mus_musculus", "ENSG00000141510")
    with pytest.raises(EnsemblError, match="not the full region"):
        sequence_region("homo_sapiens", "17", 83257400, 83257500, 1)
    with pytest.raises(EnsemblError, match="more than max_results=1"):
        overlap_region(Gene, "homo_sapiens", "17", 7000000, 8000000, "gene", 1)
