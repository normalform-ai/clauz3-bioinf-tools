"""Live smoke tests against UniProt; run with ``just live`` (``pytest -m live``)."""

import clauz3
import pytest

from cz3tools.uniprot.trusted.client import UniProtError
from cz3tools.uniprot.trusted.effects import (
    get_entry,
    map_ids,
    search,
    search_count,
)

pytestmark = pytest.mark.live


class Protein(clauz3.Row):
    accession: str
    entry_name: str
    reviewed: bool
    protein_name: str
    gene_name: str
    organism_name: str
    organism_id: int
    length: int
    function: str
    sequence: str


def test_search_and_get_entry() -> None:
    assert search_count("gene_exact", "TP53", 9606, "reviewed") == 1
    [hit] = search(Protein, "gene_exact", "TP53", 9606, "reviewed", 5)
    [entry] = get_entry(Protein, "P04637")
    assert hit == entry
    assert (entry.accession, entry.entry_name) == ("P04637", "P53_HUMAN")
    assert entry.length == len(entry.sequence) == 393
    assert "tumor suppressor" in entry.function


def test_get_isoform() -> None:
    [entry] = get_entry(Protein, "P04637-2")
    assert entry.length == 341


def test_unreviewed_search_rows_parse() -> None:
    rows = search(Protein, "protein_name", "kinase", 0, "unreviewed", 50)
    assert len(rows) == 50


@pytest.mark.parametrize("accession", ["Q15086", "A0A0A0A0A0"])
def test_merged_or_unknown_accession_is_refused(accession: str) -> None:
    with pytest.raises(UniProtError, match="HTTP (303|404)"):
        get_entry(Protein, accession)


def test_map_ids_reports_unmapped() -> None:
    ids = ["P04637", "P53_HUMAN", "NOSUCHID"]
    rows = map_ids("UniProtKB_AC-ID", "GeneID", ids, 0, 10)
    assert {(r.source_id, r.target_id, r.mapped) for r in rows} == {
        ("P04637", "7157", True),
        ("P53_HUMAN", "7157", True),
        ("NOSUCHID", "", False),
    }


def test_map_gene_name_in_one_organism() -> None:
    [row] = map_ids("Gene_Name", "UniProtKB-Swiss-Prot", ["TP53"], 9606, 10)
    assert row.target_id == "P04637"


def test_too_many_mappings_is_refused() -> None:
    with pytest.raises(UniProtError, match="more than 5"):
        map_ids("UniProtKB_AC-ID", "PDB", ["P04637"], 0, 5)
