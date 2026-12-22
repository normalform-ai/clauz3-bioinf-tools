"""UniProt contracts: call budgets, result sizes, accessions, search scope.

Call budgets are stated over the ``UniProtQuery`` event, so they cover every
effect. They count adapter calls: one search or entry call makes at most three
physical HTTP requests, and one ``map_ids`` call also polls its job. No
contract here says anything about request *rate*, which the client enforces.
"""

from clauz3.spec import ConjunctionSpec, ContractSpec, contract, effect
from clauz3.spec import no_guarantees as core_no_guarantees

from cz3tools.uniprot.trusted.effects import (
    get_entry,
    map_ids,
    search,
    search_count,
)
from cz3tools.uniprot.trusted.events import UniProtQuery

Search = effect(search, search_count)


@contract(description="No restrictions are imposed on UniProt requests.")
def no_guarantees() -> ContractSpec:
    """Impose no UniProt restrictions; other guarantees still apply."""
    return core_no_guarantees()


@contract(description="No UniProt requests are made.")
def no_requests() -> ContractSpec:
    """Guarantee the program calls no UniProt effect."""
    return UniProtQuery.empty()


@contract(description="At most {count} UniProt calls are made.")
def requests_at_most(count: int) -> ContractSpec:
    """Limit calls to all UniProt effects combined, not physical HTTP requests."""
    return UniProtQuery.count() <= count


@contract(description="At most {count} UniProt entries are fetched by accession.")
def entries_at_most(count: int) -> ContractSpec:
    """Limit ``get_entry`` calls, each of which returns one entry.

    Entries returned by searches are bounded by ``search_results_at_most``.
    """
    return effect(get_entry).count() <= count


@contract(description="UniProt searches return at most {count} entries in total.")
def search_results_at_most(count: int) -> ContractSpec:
    """Bound the sum of ``size`` over all ``search`` calls."""
    return effect(search).sum(lambda e: e.size) <= count


@contract(
    description="Only the UniProt entries {accessions} are read; none are searched."
)
def only_accessions(accessions: list[str]) -> ContractSpec:
    """Guarantee every entry read is listed, which also rules out ``search``.

    ``search_count`` and ``map_ids`` return no entries and stay allowed.
    """
    return ConjunctionSpec(
        (
            effect(get_entry).all(lambda e: e.accession in accessions),
            effect(search).empty(),
        )
    )


@contract(description="UniProt searches cover only the organisms {organism_ids}.")
def only_organisms(organism_ids: list[int]) -> ContractSpec:
    """Guarantee every search names a listed NCBI taxon id.

    Covers ``search`` and ``search_count``, not ``get_entry`` or ``map_ids``.
    """
    return Search.all(lambda e: e.organism_id in organism_ids)


@contract(description="UniProt searches cover only reviewed (Swiss-Prot) entries.")
def only_reviewed_searches() -> ContractSpec:
    """Guarantee every ``search`` and ``search_count`` asks for reviewed entries."""
    return Search.all(lambda e: e.reviewed == "reviewed")


@contract(description="Each UniProt id mapping submits at most {count} ids.")
def mapped_ids_per_request_at_most(count: int) -> ContractSpec:
    """Bound the id list of every ``map_ids`` call."""
    return effect(map_ids).all(lambda e: len(e.ids) <= count)


@contract(description="No UniProt search value contains the literal text {substring}.")
def no_value_contains(substring: str) -> ContractSpec:
    """Exclude a case-sensitive literal from every search value.

    Search values are sent to UniProt, so this is an exfiltration guard for
    one known string, not general secret detection.
    """
    return Search.all(lambda e: substring not in e.value)
