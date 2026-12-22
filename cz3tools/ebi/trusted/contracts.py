"""EBI contracts: services, resources, call budgets, page sizes, proteins.

Policies are stated over the events in ``events.py``, so they cover every
effect that reads a service or resource. Budgets count adapter calls; one call
may make up to three physical HTTP requests when EBI asks for a retry. No
contract here says anything about request *rate*, which the client enforces at
runtime.
"""

from clauz3.events import Event
from clauz3.spec import ConjunctionSpec, ContractSpec, contract, effect
from clauz3.spec import no_guarantees as core_no_guarantees

from cz3tools.ebi.trusted.effects import (
    chembl_activities,
    interpro_protein_matches,
    quickgo_annotation_count,
    quickgo_annotations,
)
from cz3tools.ebi.trusted.events import (
    ChemblActivityQuery,
    ChemblMoleculeQuery,
    ChemblQuery,
    ChemblTargetQuery,
    EbiQuery,
    InterProEntryQuery,
    InterProProteinQuery,
    InterProQuery,
    QuickGoAnnotationQuery,
    QuickGoQuery,
    QuickGoTermQuery,
)

SERVICES: dict[str, type[Event]] = {
    "quickgo": QuickGoQuery,
    "interpro": InterProQuery,
    "chembl": ChemblQuery,
}
RESOURCES: dict[str, type[Event]] = {
    "quickgo/term": QuickGoTermQuery,
    "quickgo/annotation": QuickGoAnnotationQuery,
    "interpro/entry": InterProEntryQuery,
    "interpro/protein": InterProProteinQuery,
    "chembl/molecule": ChemblMoleculeQuery,
    "chembl/target": ChemblTargetQuery,
    "chembl/activity": ChemblActivityQuery,
}

Paged = effect(quickgo_annotations, interpro_protein_matches, chembl_activities)
ByProtein = effect(
    quickgo_annotations, quickgo_annotation_count, interpro_protein_matches
)


def _only(allowed: list[str], events: dict[str, type[Event]]) -> ContractSpec:
    """Forbid every event whose name is not in ``allowed``."""
    unknown = sorted(set(allowed) - set(events))
    if unknown:
        raise ValueError(f"unknown names {unknown}; choose from {sorted(events)}")
    return ConjunctionSpec(
        tuple(event.empty() for name, event in events.items() if name not in allowed)
    )


@contract(description="No restrictions are imposed on EBI requests.")
def no_guarantees() -> ContractSpec:
    """Impose no EBI restrictions; other guarantees still apply."""
    return core_no_guarantees()


@contract(description="No EBI requests are made.")
def no_requests() -> ContractSpec:
    """Guarantee the program calls no EBI effect."""
    return EbiQuery.empty()


@contract(description="Only the EBI services {services} are queried.")
def only_services(services: list[str]) -> ContractSpec:
    """Guarantee every EBI request goes to a listed service.

    Services are ``quickgo``, ``interpro`` and ``chembl``; other names raise.
    """
    return _only(services, SERVICES)


@contract(description="Only the EBI resources {resources} are read.")
def only_resources(resources: list[str]) -> ContractSpec:
    """Guarantee every EBI request reads a listed resource.

    Resources are ``quickgo/term``, ``quickgo/annotation``, ``interpro/entry``,
    ``interpro/protein``, ``chembl/molecule``, ``chembl/target`` and
    ``chembl/activity``; other names raise.
    """
    return _only(resources, RESOURCES)


@contract(description="At most {count} EBI calls are made.")
def requests_at_most(count: int) -> ContractSpec:
    """Limit calls to all EBI effects combined.

    Counts adapter calls, not physical HTTP requests: each call makes one
    request plus at most two retries.
    """
    return EbiQuery.count() <= count


@contract(description="At most {count} calls are made to the EBI service {service}.")
def service_requests_at_most(service: str, count: int) -> ContractSpec:
    """Limit calls to one of ``quickgo``, ``interpro`` or ``chembl``."""
    return SERVICES[service].count() <= count


@contract(description="Each EBI list request returns at most {count} rows.")
def rows_per_request_at_most(count: int) -> ContractSpec:
    """Bound ``limit`` in every annotation, protein-match and activity list call.

    The other effects return one row, or one row per requested GO id.
    """
    return Paged.all(lambda e: e.limit <= count)


@contract(description="Only the proteins {accessions} are looked up at EBI.")
def only_proteins(accessions: list[str]) -> ContractSpec:
    """Guarantee every QuickGO and InterPro protein query uses a listed accession.

    Does not cover ChEMBL targets, which are identified by ChEMBL id.
    """
    return ByProtein.all(lambda e: e.accession in accessions)
