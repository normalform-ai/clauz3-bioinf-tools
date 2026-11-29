"""Live smoke tests against NCBI; run with ``just live`` (``pytest -m live``)."""

import clauz3
import pytest

from cz3tools.ncbi.trusted.client import NcbiError
from cz3tools.ncbi.trusted.effects import (
    efetch,
    elink,
    esearch,
    esearch_count,
    esummary,
)

pytestmark = pytest.mark.live


class Gene(clauz3.Row):
    uid: str
    name: str
    chromosome: str


def test_search_summarize_fetch() -> None:
    assert esearch_count("gene", "TP53[sym] AND human[orgn]") == 1
    ids = esearch("gene", "TP53[sym] AND human[orgn]", 5)
    assert ids == ["7157"]
    [gene] = esummary(Gene, "gene", ids)
    assert (gene.name, gene.chromosome) == ("TP53", "17")
    assert efetch("nuccore", ["NM_000546.6"], "fasta", "text").startswith(
        ">NM_000546.6"
    )


def test_broadened_query_is_refused() -> None:
    with pytest.raises(NcbiError, match="not run the query as submitted"):
        esearch("gene", "TP53[sym] AND zzqxnonsenseword", 5)


def test_unknown_id_is_refused() -> None:
    with pytest.raises(NcbiError, match="cannot get document summary"):
        esummary(Gene, "gene", ["999999999999"])


def test_too_many_links_is_refused() -> None:
    with pytest.raises(NcbiError, match="more than retmax"):
        elink("gene", "pubmed", "gene_pubmed", "7157", 10)
