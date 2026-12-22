"""What Ensembl effects do, stated over the species whose data they read.

Every effect performs exactly one :class:`EnsemblQuery`, so a species policy
covers every effect, including ones added later.
"""

from cz3tools.biocore.trusted.events import ServiceQuery


class EnsemblQuery(ServiceQuery):
    """One query to the Ensembl REST service about ``species``.

    The service is always ``ensembl`` (host ``rest.ensembl.org``); it is fixed
    by the event class rather than recorded as a field.

    >>> EnsemblQuery("homo_sapiens").service
    'ensembl'
    """

    service = "ensembl"
    species: str
