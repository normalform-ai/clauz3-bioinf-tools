"""NCBI E-utilities contracts: databases, call budgets, request sizes, terms.

Database policies are stated over the ``EntrezQuery`` event, so they cover
every effect that reads a database (``elink`` reads two). Budgets count
adapter calls; one call may make up to three physical HTTP requests when NCBI
asks for a retry. No contract here says anything about request *rate*, which
the effect bodies enforce at runtime.
"""

from clauz3.spec import ContractSpec, contract, effect
from clauz3.spec import no_guarantees as core_no_guarantees

from cz3tools.ncbi.trusted.effects import (
    efetch,
    elink,
    esearch,
    esearch_count,
    esummary,
)
from cz3tools.ncbi.trusted.events import EntrezQuery

Request = effect(esearch, esearch_count, esummary, efetch, elink)
Search = effect(esearch, esearch_count)
ByIds = effect(esummary, efetch)


@contract(description="No restrictions are imposed on NCBI requests.")
def no_guarantees() -> ContractSpec:
    """Impose no NCBI restrictions; other guarantees still apply."""
    return core_no_guarantees()


@contract(description="No NCBI requests are made.")
def no_requests() -> ContractSpec:
    """Guarantee the program calls no NCBI effect."""
    return Request.empty()


@contract(description="Only the Entrez databases {databases} are queried.")
def only_databases(databases: list[str]) -> ContractSpec:
    """Guarantee every searched, summarized, fetched or linked database is listed.

    For ``elink`` both the source and target database must be listed.
    """
    return EntrezQuery.all(lambda e: e.db in databases)


@contract(description="At most {count} NCBI calls are made.")
def requests_at_most(count: int) -> ContractSpec:
    """Limit calls to all NCBI effects combined.

    Counts adapter calls, not physical HTTP requests: each call makes one
    request plus at most two retries.
    """
    return Request.count() <= count


@contract(description="At most {count} NCBI searches are made.")
def searches_at_most(count: int) -> ContractSpec:
    """Limit ``esearch`` plus ``esearch_count`` calls."""
    return Search.count() <= count


@contract(description="Each NCBI search returns at most {retmax} UIDs.")
def search_page_at_most(retmax: int) -> ContractSpec:
    """Guarantee every ``esearch`` call passes ``retmax`` no larger than this."""
    return effect(esearch).all(lambda e: e.retmax <= retmax)


@contract(description="Each NCBI summary or fetch requests at most {count} ids.")
def ids_per_request_at_most(count: int) -> ContractSpec:
    """Bound the id list of every ``esummary`` and ``efetch`` call."""
    return ByIds.all(lambda e: len(e.ids) <= count)


@contract(description="At most {count} ids are summarized or fetched in total.")
def ids_requested_at_most(count: int) -> ContractSpec:
    """Bound the total number of ids across all ``esummary``/``efetch`` calls.

    Clauz3 cannot yet prove this for calls made inside a loop; batch ids into
    one call or use ``requests_at_most`` with ``ids_per_request_at_most``.
    """
    return ByIds.sum(lambda e: len(e.ids)) <= count


@contract(description="Every NCBI search term is one of {terms}.")
def only_terms(terms: list[str]) -> ContractSpec:
    """Guarantee every search uses exactly one of the listed query strings."""
    return Search.all(lambda e: e.term in terms)


@contract(description="No NCBI search term contains the literal text {substring}.")
def no_term_contains(substring: str) -> ContractSpec:
    """Exclude a case-sensitive literal from every search term.

    Search terms are sent to NCBI, so this is an exfiltration guard for one
    known string, not general secret detection.
    """
    return Search.all(lambda e: substring not in e.term)
