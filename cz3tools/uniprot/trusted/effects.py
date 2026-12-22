"""Trusted UniProt effects: search and read UniProtKB entries, and map ids.

Each effect reads from ``rest.uniprot.org`` using fixed paths and typed
arguments; no effect accepts a URL or UniProt query syntax. Every call
performs one ``UniProtQuery`` event. Bodies run only under ``clauz3 run``.

Preconditions repeat each allowlist as a literal because precondition lambdas
cannot reference module constants; the constants below are the runtime copies
and the tests check that both agree.

Agents should pass every argument explicitly: contracts cannot see defaults.
"""

from __future__ import annotations

from typing import TypeVar

import clauz3
import deal
from clauz3.events import performs

from cz3tools.uniprot.trusted import parse
from cz3tools.uniprot.trusted.client import UniProtError, default_client
from cz3tools.uniprot.trusted.events import UniProtQuery
from cz3tools.uniprot.trusted.parse import IdMapping

RowT = TypeVar("RowT", bound=clauz3.Row)

SEARCH_FIELDS = ("ec", "gene", "gene_exact", "go", "protein_name")
# Id types that map to and from UniProtKB.
EXTERNAL_IDS = (
    "ChEMBL", "Ensembl", "Ensembl_Protein", "Ensembl_Transcript", "FlyBase",
    "GeneID", "Gene_Name", "HGNC", "KEGG", "MGI", "OMA", "PDB", "PomBase",
    "RGD", "RefSeq_Nucleotide", "RefSeq_Protein", "Reactome", "SGD", "STRING",
    "UniParc", "WormBase", "ZFIN",
)  # fmt: skip
MAX_POLLS = 30
POLL_SECONDS = 2.0


@clauz3.requires(
    lambda field, value, organism_id, reviewed: field in [
        "ec", "gene", "gene_exact", "go", "protein_name",
    ],
    message="field must be a supported search field",
)  # fmt: skip
@clauz3.requires(
    lambda field, value, organism_id, reviewed: 0 < len(value) and len(value) <= 200,
    message="value must be 1-200 characters",
)
@clauz3.requires(
    lambda field, value, organism_id, reviewed: organism_id >= 0,
    message="organism_id must be an NCBI taxon id, or 0 for any organism",
)
@clauz3.requires(
    lambda field, value, organism_id, reviewed: (
        reviewed in ["reviewed", "unreviewed", "any"]
    ),
    message="reviewed must be reviewed, unreviewed or any",
)
@clauz3.ensures(lambda result: result >= 0)
@deal.has("network", "io", "global", "import")
@clauz3.trusted
@performs(lambda: UniProtQuery())
def search_count(field: str, value: str, organism_id: int, reviewed: str) -> int:
    """Return how many UniProtKB entries match, fetching none.

    Arguments are those of ``search``.
    """
    query = parse.search_query(field, value, organism_id, reviewed)
    params = {"query": query, "format": "json", "size": "0"}
    return parse.total_results(default_client().get("uniprotkb/search", params))


@clauz3.requires(
    lambda schema, field, value, organism_id, reviewed, size: field in [
        "ec", "gene", "gene_exact", "go", "protein_name",
    ],
    message="field must be a supported search field",
)  # fmt: skip
@clauz3.requires(
    lambda schema, field, value, organism_id, reviewed, size: (
        0 < len(value) and len(value) <= 200
    ),
    message="value must be 1-200 characters",
)
@clauz3.requires(
    lambda schema, field, value, organism_id, reviewed, size: organism_id >= 0,
    message="organism_id must be an NCBI taxon id, or 0 for any organism",
)
@clauz3.requires(
    lambda schema, field, value, organism_id, reviewed, size: (
        reviewed in ["reviewed", "unreviewed", "any"]
    ),
    message="reviewed must be reviewed, unreviewed or any",
)
@clauz3.requires(
    lambda schema, field, value, organism_id, reviewed, size: 1 <= size and size <= 500,
    message="size must be between 1 and 500",
)
@clauz3.ensures(
    lambda schema, field, value, organism_id, reviewed, size, result: (
        len(result) <= size
    )
)
@deal.has("network", "io", "global", "import")
@clauz3.trusted
@performs(lambda: UniProtQuery())
def search(
    schema: type[RowT],
    field: str,
    value: str,
    organism_id: int,
    reviewed: str,
    size: int,
) -> list[RowT]:
    """Return up to ``size`` UniProtKB entries whose ``field`` matches ``value``.

    ``value`` is matched as one phrase, never parsed as query syntax: a value
    containing a quote, backslash or wildcard raises. ``ec`` takes a four-part
    EC number and ``go`` a GO id. ``organism_id`` is an exact NCBI taxon id (0
    for any), and ``reviewed`` selects Swiss-Prot (``reviewed``), TrEMBL
    (``unreviewed``) or ``any``. The result is the first page in UniProt's
    relevance order, not necessarily every match; use ``search_count`` first.

    ``schema`` fields are described under ``get_entry``. ``value`` is sent to
    UniProt, so it is a data channel to an external service.
    """
    params = {
        "query": parse.search_query(field, value, organism_id, reviewed),
        "fields": parse.fields_param(schema),
        "format": "json",
        "size": str(size),
    }
    response = default_client().get("uniprotkb/search", params)
    return parse.search_rows(response, schema, organism_id, reviewed, size)


@clauz3.ensures(lambda result: len(result) == 1)
@deal.has("network", "io", "global", "import")
@clauz3.trusted
@performs(lambda: UniProtQuery())
def get_entry(schema: type[RowT], accession: str) -> list[RowT]:
    """Return the UniProtKB entry ``accession`` as a one-row list.

    ``schema`` fields are chosen from ``accession``, ``entry_name``,
    ``protein_name``, ``gene_name``, ``organism_name``, ``function``,
    ``sequence`` (``str``), ``organism_id``, ``length`` (``int``) and
    ``reviewed`` (``bool``). ``protein_name``, ``gene_name`` and ``function``
    are empty strings when the entry has none.

    An isoform id such as ``P04637-2`` is accepted. Raises if the accession is
    malformed, unknown, deleted, or merged into another entry.
    """
    parse.check_accession(accession)
    params = {"fields": parse.fields_param(schema)}
    response = default_client().get(f"uniprotkb/{accession}.json", params)
    return [parse.entry_row(response, accession, schema)]


@clauz3.requires(
    lambda source, target, ids, taxon_id, max_results: (
        source == "UniProtKB_AC-ID" and target in [
            "ChEMBL", "Ensembl", "Ensembl_Protein", "Ensembl_Transcript",
            "FlyBase", "GeneID", "Gene_Name", "HGNC", "KEGG", "MGI", "OMA",
            "PDB", "PomBase", "RGD", "RefSeq_Nucleotide", "RefSeq_Protein",
            "Reactome", "SGD", "STRING", "UniParc", "WormBase", "ZFIN",
        ]
    ) or (
        target in ["UniProtKB", "UniProtKB-Swiss-Prot"] and source in [
            "ChEMBL", "Ensembl", "Ensembl_Protein", "Ensembl_Transcript",
            "FlyBase", "GeneID", "Gene_Name", "HGNC", "KEGG", "MGI", "OMA",
            "PDB", "PomBase", "RGD", "RefSeq_Nucleotide", "RefSeq_Protein",
            "Reactome", "SGD", "STRING", "UniParc", "WormBase", "ZFIN",
        ]
    ),
    message="map from UniProtKB_AC-ID to an external id type, or the reverse",
)  # fmt: skip
@clauz3.requires(
    lambda source, target, ids, taxon_id, max_results: 0 < len(ids) and len(ids) <= 100,
    message="ids must contain 1-100 ids",
)
@clauz3.requires(
    lambda source, target, ids, taxon_id, max_results: (
        taxon_id == 0 or (taxon_id > 0 and source == "Gene_Name")
    ),
    message="taxon_id must be 0 unless source is Gene_Name",
)
@clauz3.requires(
    lambda source, target, ids, taxon_id, max_results: (
        1 <= max_results and max_results <= 500
    ),
    message="max_results must be between 1 and 500",
)
@clauz3.ensures(
    lambda source, target, ids, taxon_id, max_results, result: (
        len(result) <= max_results
    )
)
@deal.has("network", "io", "global", "import")
@clauz3.trusted
@performs(lambda: UniProtQuery())
def map_ids(
    source: str, target: str, ids: list[str], taxon_id: int, max_results: int
) -> list[IdMapping]:
    """Map ``ids`` between UniProtKB and another database.

    Submits one mapping job, waits up to about a minute for it, and returns
    one row per mapping plus one ``mapped=False`` row (empty ``target_id``)
    per id without a mapping. An id can have several mappings. Raises if there
    are more than ``max_results`` rows, rather than truncating.

    ``taxon_id`` restricts ``Gene_Name`` lookups to one organism (0 for any).
    """
    parse.check_mapping_ids(ids)
    form = {"from": source, "to": target, "ids": ",".join(ids)}
    if taxon_id:
        form["taxId"] = str(taxon_id)
    client = default_client()
    job = parse.job_id(client.post("idmapping/run", form))
    for _ in range(MAX_POLLS):
        # A finished job answers 303, pointing at the results.
        status = client.get(f"idmapping/status/{job}", {}, accept=(200, 303))
        if parse.job_finished(status):
            break
        client.sleep(POLL_SECONDS)
    else:
        raise UniProtError(f"idmapping job {job} did not finish in time")
    results = client.get(f"idmapping/results/{job}", {"size": "500"})
    return parse.mappings(results, ids, max_results)
