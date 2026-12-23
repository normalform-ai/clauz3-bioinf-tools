"""What Ensembl effects do, stated over the species whose data they read.

Every effect performs exactly one :class:`EnsemblQuery`, so a species policy
covers every effect, including ones added later. The VEP effects also perform
:class:`VariantEgress`, because they send a variant to the service.
"""

from cz3tools.biocore.trusted.events import Egress, ServiceQuery


class EnsemblQuery(ServiceQuery):
    """One query to the Ensembl REST service about ``species``.

    The service is always ``ensembl`` (host ``rest.ensembl.org``); it is fixed
    by the event class rather than recorded as a field.

    >>> EnsemblQuery("homo_sapiens").service
    'ensembl'
    """

    service = "ensembl"
    species: str


class VariantEgress(Egress):
    """A variant is sent to Ensembl VEP.

    >>> VariantEgress().service, VariantEgress().kind
    ('ensembl', 'variant')
    """

    service = "ensembl"
    kind = "variant"
