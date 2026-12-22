"""What the structure effects do, stated over the text each sends to a service.

The service notion here is the event class: ``RcsbQuery`` is any request to an
RCSB PDB host, ``AlphaFoldQuery`` any request to AlphaFold DB, and both are
``StructureQuery``. A contract over ``StructureQuery`` covers every effect,
including ones added later. (``@performs`` accepts only effect parameters as
field values, so the service cannot be a literal ``service`` field.)

``alphafold_download`` also performs the stdlib filesystem ``Write`` event, so
filesystem contracts constrain where it saves files. ``pdb_search_sequence``
also performs ``SequenceEgress``.
"""

from cz3tools.biocore.trusted.events import Egress, ServiceQuery


class StructureQuery(ServiceQuery):
    """``query`` (an id, accession, sequence or text) is sent to a service.

    Each service names itself on its own subclass:

    >>> RcsbQuery("4HHB").service, AlphaFoldQuery("P04637").service
    ('rcsb', 'alphafold')
    """

    query: str


class RcsbQuery(StructureQuery):
    """Service: RCSB PDB (search.rcsb.org or data.rcsb.org)."""

    service = "rcsb"


class AlphaFoldQuery(StructureQuery):
    """Service: AlphaFold DB (alphafold.ebi.ac.uk)."""

    service = "alphafold"


class SequenceEgress(Egress):
    """A protein sequence is sent to RCSB PDB's sequence search.

    >>> SequenceEgress().service, SequenceEgress().kind
    ('rcsb', 'sequence')
    """

    service = "rcsb"
    kind = "sequence"
