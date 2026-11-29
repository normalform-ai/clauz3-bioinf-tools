"""Trusted NCBI E-utilities effects: search, summarize, fetch and link records.

Each effect is a read-only GET against ``eutils.ncbi.nlm.nih.gov`` built from
fixed endpoint names and typed arguments; no effect accepts a URL. The prover
records each call as a fact and performs one ``EntrezQuery(db)`` event per
database read. Bodies run only under ``clauz3 run``.

Preconditions repeat the database allowlist as a literal because precondition
lambdas cannot reference module constants; ``DATABASES`` is the runtime copy
and the tests check that both agree.

Agents should pass every argument explicitly: defaults are not recorded in
effect facts, so contracts cannot see them. API keys and contact email come
from ``NCBI_API_KEY`` / ``NCBI_EMAIL`` and never appear as arguments.
"""

from __future__ import annotations

from typing import TypeVar

import clauz3
import deal
from clauz3.events import performs

from cz3tools.ncbi.trusted import parse
from cz3tools.ncbi.trusted.client import default_client
from cz3tools.ncbi.trusted.events import EntrezQuery

RowT = TypeVar("RowT", bound=clauz3.Row)

DATABASES = (
    "assembly", "bioproject", "biosample", "clinvar", "gds", "gene", "medgen",
    "mesh", "nuccore", "pmc", "protein", "pubmed", "snp", "sra", "structure",
    "taxonomy",
)  # fmt: skip
RETTYPES = ("abstract", "acc", "fasta", "gb", "gp", "medline", "uilist", "xml")
RETMODES = ("text", "xml")
MAX_SEARCH_RESULTS = 500
MAX_IDS_PER_REQUEST = 200
MAX_LINKS = 1000
MAX_TERM_LENGTH = 1000


@clauz3.requires(
    lambda db, term, retmax: db in [
        "assembly", "bioproject", "biosample", "clinvar", "gds", "gene", "medgen",
        "mesh", "nuccore", "pmc", "protein", "pubmed", "snp", "sra", "structure",
        "taxonomy",
    ],
    message="db must be a supported Entrez database",
)  # fmt: skip
@clauz3.requires(
    lambda db, term, retmax: 0 < len(term) and len(term) <= 1000,
    message="term must be 1-1000 characters",
)
@clauz3.requires(
    lambda db, term, retmax: 1 <= retmax and retmax <= 500,
    message="retmax must be between 1 and 500",
)
@clauz3.ensures(lambda db, term, retmax, result: len(result) <= retmax)
@deal.has("network", "io", "global", "import")
@clauz3.trusted
@performs(lambda db: EntrezQuery(db))
def esearch(db: str, term: str, retmax: int) -> list[str]:
    """Search Entrez database ``db`` and return up to ``retmax`` UIDs.

    Returns the first ``retmax`` UIDs in NCBI's default sort order, which is a
    page, not necessarily every match; use ``esearch_count`` first to learn the
    total. Raises if NCBI dropped or ignored any part of ``term`` (it otherwise
    silently answers a broader query) and on any NCBI error. ``term`` is sent
    to NCBI verbatim, so it is a data channel to an external service.
    """
    params = {"db": db, "term": term, "retmax": str(retmax), "retmode": "json"}
    return parse.search_ids(default_client().get("esearch.fcgi", params), retmax)


@clauz3.requires(
    lambda db, term: db in [
        "assembly", "bioproject", "biosample", "clinvar", "gds", "gene", "medgen",
        "mesh", "nuccore", "pmc", "protein", "pubmed", "snp", "sra", "structure",
        "taxonomy",
    ],
    message="db must be a supported Entrez database",
)  # fmt: skip
@clauz3.requires(
    lambda db, term: 0 < len(term) and len(term) <= 1000,
    message="term must be 1-1000 characters",
)
@clauz3.ensures(lambda result: result >= 0)
@deal.has("network", "io", "global", "import")
@clauz3.trusted
@performs(lambda db: EntrezQuery(db))
def esearch_count(db: str, term: str) -> int:
    """Return how many records in ``db`` match ``term``, fetching no UIDs.

    Raises, like ``esearch``, if NCBI did not run ``term`` as submitted.
    """
    params = {"db": db, "term": term, "retmax": "0", "retmode": "json"}
    return parse.search_count(default_client().get("esearch.fcgi", params))


@clauz3.requires(
    lambda schema, db, ids: db in [
        "assembly", "bioproject", "biosample", "clinvar", "gds", "gene", "medgen",
        "mesh", "nuccore", "pmc", "protein", "pubmed", "snp", "sra", "structure",
        "taxonomy",
    ],
    message="db must be a supported Entrez database",
)  # fmt: skip
@clauz3.requires(
    lambda schema, db, ids: 0 < len(ids) and len(ids) <= 200,
    message="ids must contain 1-200 UIDs",
)
@clauz3.ensures(lambda schema, db, ids, result: len(result) == len(ids))
@deal.has("network", "io", "global", "import")
@clauz3.trusted
@performs(lambda db: EntrezQuery(db))
def esummary(schema: type[RowT], db: str, ids: list[str]) -> list[RowT]:
    """Return one ``schema`` row per UID in ``ids``, in request order.

    ``schema`` field names are esummary document keys and must be ``str``,
    ``int`` or ``bool``; nested values (author lists, genomic coordinates) are
    not supported. Raises if any UID is malformed, duplicated or unknown to
    NCBI, or if a record lacks a requested field.
    """
    parse.schema_fields(schema)
    parse.check_ids(ids)
    params = {"db": db, "id": ",".join(ids), "retmode": "json"}
    return parse.summaries(default_client().get("esummary.fcgi", params), ids, schema)


@clauz3.requires(
    lambda db, ids, rettype, retmode: db in [
        "assembly", "bioproject", "biosample", "clinvar", "gds", "gene", "medgen",
        "mesh", "nuccore", "pmc", "protein", "pubmed", "snp", "sra", "structure",
        "taxonomy",
    ],
    message="db must be a supported Entrez database",
)  # fmt: skip
@clauz3.requires(
    lambda db, ids, rettype, retmode: 0 < len(ids) and len(ids) <= 200,
    message="ids must contain 1-200 UIDs or accessions",
)
@clauz3.requires(
    lambda db, ids, rettype, retmode: rettype in [
        "abstract", "acc", "fasta", "gb", "gp", "medline", "uilist", "xml",
    ],
    message="rettype must be a supported efetch rettype",
)  # fmt: skip
@clauz3.requires(
    lambda db, ids, rettype, retmode: retmode in ["text", "xml"],
    message="retmode must be text or xml",
)
@deal.has("network", "io", "global", "import")
@clauz3.trusted
@performs(lambda db: EntrezQuery(db))
def efetch(db: str, ids: list[str], rettype: str, retmode: str) -> str:
    """Return full records for ``ids`` as text, e.g. FASTA or GenBank.

    ``ids`` may be UIDs or accession.version strings. NCBI decides which
    ``rettype``/``retmode`` pairs a database supports; an unsupported pair is
    reported by NCBI and raised here. Responses over 20 MB are refused.
    """
    parse.check_ids(ids, parse.ACCESSION_PATTERN)
    params = {"db": db, "id": ",".join(ids), "rettype": rettype, "retmode": retmode}
    return parse.fetched_text(default_client().get("efetch.fcgi", params))


@clauz3.requires(
    lambda dbfrom, db, linkname, uid, retmax: dbfrom in [
        "assembly", "bioproject", "biosample", "clinvar", "gds", "gene", "medgen",
        "mesh", "nuccore", "pmc", "protein", "pubmed", "snp", "sra", "structure",
        "taxonomy",
    ] and db in [
        "assembly", "bioproject", "biosample", "clinvar", "gds", "gene", "medgen",
        "mesh", "nuccore", "pmc", "protein", "pubmed", "snp", "sra", "structure",
        "taxonomy",
    ],
    message="dbfrom and db must be supported Entrez databases",
)  # fmt: skip
@clauz3.requires(
    lambda dbfrom, db, linkname, uid, retmax: 1 <= retmax and retmax <= 1000,
    message="retmax must be between 1 and 1000",
)
@clauz3.requires(
    lambda dbfrom, db, linkname, uid, retmax: linkname.startswith(dbfrom + "_"),
    message="linkname must start with <dbfrom>_",
)
@clauz3.ensures(lambda dbfrom, db, linkname, uid, retmax, result: len(result) <= retmax)
@deal.has("network", "io", "global", "import")
@clauz3.trusted
@performs(lambda dbfrom, db: [EntrezQuery(dbfrom), EntrezQuery(db)])
def elink(dbfrom: str, db: str, linkname: str, uid: str, retmax: int) -> list[str]:
    """Return UIDs in ``db`` linked from record ``uid`` in ``dbfrom``.

    ``linkname`` selects one Entrez link set, e.g. ``gene_pubmed`` or
    ``protein_gene``. An existing record with no such links yields ``[]``.
    Raises if there are more than ``retmax`` links, rather than truncating.
    """
    parse.check_ids([uid])
    params = {
        "dbfrom": dbfrom,
        "db": db,
        "id": uid,
        "linkname": linkname,
        "retmode": "json",
    }
    body = default_client().get("elink.fcgi", params)
    return parse.linked_ids(body, db, linkname, retmax)
