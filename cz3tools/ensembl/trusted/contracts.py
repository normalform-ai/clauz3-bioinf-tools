"""Ensembl contracts: species, call budgets, region and sequence size, egress.

The species policy is stated over the ``EnsemblQuery`` event, so it covers
every effect. Budgets count adapter calls; one call may make up to three
physical HTTP requests when Ensembl asks for a retry. No contract here says
anything about request *rate*, which the effect bodies enforce at runtime.
"""

from clauz3.spec import ContractSpec, contract, effect
from clauz3.spec import no_guarantees as core_no_guarantees

from cz3tools.ensembl.trusted.effects import (
    lookup_id,
    lookup_symbol,
    overlap_region,
    sequence_id,
    sequence_region,
    vep_hgvs,
    vep_region,
)
from cz3tools.ensembl.trusted.events import EnsemblQuery

Request = effect(
    lookup_id,
    lookup_symbol,
    sequence_id,
    sequence_region,
    overlap_region,
    vep_hgvs,
    vep_region,
)
Region = effect(sequence_region, overlap_region, vep_region)
Vep = effect(vep_hgvs, vep_region)


@contract(description="No restrictions are imposed on Ensembl requests.")
def no_guarantees() -> ContractSpec:
    """Impose no Ensembl restrictions; other guarantees still apply."""
    return core_no_guarantees()


@contract(description="No Ensembl requests are made.")
def no_requests() -> ContractSpec:
    """Guarantee the program calls no Ensembl effect."""
    return Request.empty()


@contract(description="Only the species {species} are queried in Ensembl.")
def only_species(species: list[str]) -> ContractSpec:
    """Guarantee every Ensembl call names one of the listed species."""
    return EnsemblQuery.all(lambda e: e.species in species)


@contract(description="At most {count} Ensembl calls are made.")
def requests_at_most(count: int) -> ContractSpec:
    """Limit calls to all Ensembl effects combined.

    Counts adapter calls, not physical HTTP requests: each call makes one
    request plus at most two retries.
    """
    return Request.count() <= count


@contract(description="Each Ensembl region query spans at most {length} bases.")
def region_length_at_most(length: int) -> ContractSpec:
    """Bound the span of every sequence, overlap and VEP region.

    Calls that name an id, symbol or HGVS variant pass no region; bound
    sequences fetched by id with ``id_sequence_length_at_most``.
    """
    return Region.all(lambda e: e.end - e.start + 1 <= length)


@contract(description="Each Ensembl sequence by id has at most {length} letters.")
def id_sequence_length_at_most(length: int) -> ContractSpec:
    """Guarantee every ``sequence_id`` call passes ``max_length`` within this.

    Sequences fetched by region are bounded by ``region_length_at_most``.
    """
    return effect(sequence_id).all(lambda e: e.max_length <= length)


@contract(description="At most {count} variants are sent to Ensembl VEP.")
def variants_sent_at_most(count: int) -> ContractSpec:
    """Limit VEP calls; each sends exactly one variant to Ensembl."""
    return Vep.count() <= count


@contract(description="No variants are sent to Ensembl VEP.")
def no_variants_sent() -> ContractSpec:
    """Guarantee no VEP call is made, by HGVS or by region."""
    return Vep.empty()
