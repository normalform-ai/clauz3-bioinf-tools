"""RCSB PDB and AlphaFold DB contracts: services, call budgets, queries.

Policies are stated over the events in ``events.py``, so they cover every
effect of this library. Budgets count adapter calls; one call may make up to
three physical HTTP requests when a service asks for a retry.

Where downloads are saved is a filesystem policy: use
``only_writes_files_under(clauz3.DirectoryPath("results"))`` from
``cz3tools.filesystem.trusted.contracts``.
"""

from clauz3.spec import ContractSpec, contract, effect
from clauz3.spec import no_guarantees as core_no_guarantees

from cz3tools.pdb_alphafold.trusted.effects import (
    alphafold_download,
    pdb_search_sequence,
    pdb_search_text,
    pdb_search_uniprot,
)
from cz3tools.pdb_alphafold.trusted.events import (
    AlphaFoldQuery,
    RcsbQuery,
    StructureQuery,
)

Download = effect(alphafold_download)
Search = effect(pdb_search_text, pdb_search_uniprot, pdb_search_sequence)


@contract(description="No restrictions are imposed on PDB or AlphaFold requests.")
def no_guarantees() -> ContractSpec:
    """Impose no structure-database restrictions; other guarantees still apply."""
    return core_no_guarantees()


@contract(description="No PDB or AlphaFold DB requests are made.")
def no_requests() -> ContractSpec:
    """Guarantee the program calls no effect of this library."""
    return StructureQuery.empty()


@contract(description="No requests are made to RCSB PDB.")
def no_rcsb_requests() -> ContractSpec:
    """Guarantee nothing is sent to RCSB; AlphaFold DB is still allowed."""
    return RcsbQuery.empty()


@contract(description="No requests are made to AlphaFold DB.")
def no_alphafold_requests() -> ContractSpec:
    """Guarantee nothing is sent to AlphaFold DB; RCSB is still allowed."""
    return AlphaFoldQuery.empty()


@contract(description="At most {count} PDB and AlphaFold DB calls are made.")
def requests_at_most(count: int) -> ContractSpec:
    """Limit calls to all effects combined, downloads included.

    Counts adapter calls, not physical HTTP requests: each call makes one
    request plus at most two retries.
    """
    return StructureQuery.count() <= count


@contract(description="At most {count} AlphaFold DB files are downloaded.")
def downloads_at_most(count: int) -> ContractSpec:
    """Limit ``alphafold_download`` calls; each writes one file of up to 100 MB."""
    return Download.count() <= count


@contract(description="No AlphaFold DB files are downloaded.")
def no_downloads() -> ContractSpec:
    """Guarantee this library writes no file."""
    return Download.empty()


@contract(description="Each PDB search returns at most {count} ids.")
def search_page_at_most(count: int) -> ContractSpec:
    """Guarantee every id-returning search passes ``max_results`` within this."""
    return Search.all(lambda e: e.max_results <= count)


@contract(description="Only {queries} are sent to RCSB PDB or AlphaFold DB.")
def only_queries(queries: list[str]) -> ContractSpec:
    """Guarantee every id, accession, sequence or search text sent is listed.

    A download sends its model id (``AF-P04637-F1``), not the accession, so
    list both when a program looks up and downloads a model.
    """
    return StructureQuery.all(lambda e: e.query in queries)


@contract(description="Nothing sent to PDB or AlphaFold DB contains {substring}.")
def no_query_contains(substring: str) -> ContractSpec:
    """Exclude a case-sensitive literal from everything sent.

    An exfiltration guard for one known string, not general secret detection.
    """
    return StructureQuery.all(lambda e: substring not in e.query)
