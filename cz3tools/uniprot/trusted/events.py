"""What UniProt effects do: each call queries one external service, UniProt."""

from cz3tools.biocore.trusted.events import ServiceQuery


class UniProtQuery(ServiceQuery):
    """The UniProt service (``rest.uniprot.org``) is queried once.

    The service is fixed by the class itself, so the event has no fields:
    ``@performs`` only accepts a trusted function's own parameters as field
    values, and no effect takes a service or host argument.

    >>> UniProtQuery().service
    'uniprot'
    """

    service = "uniprot"
