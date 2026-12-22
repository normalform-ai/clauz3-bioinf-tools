"""What EBI effects do, stated over the service and resource they read.

The *service* is the EBI application that answers a request (QuickGO, InterPro
or ChEMBL) and the *resource* is the kind of record read from it. Event fields
can only hold effect parameters, and an effect's service is fixed rather than
passed in, so both are event classes instead of fields: a contract over
``ChemblQuery`` covers every ChEMBL effect, and one over ``EbiQuery`` covers
every effect in this library.

A new event class must also be added to ``SERVICES`` or ``RESOURCES`` in
``contracts.py``; a test checks that every effect is covered by both.
"""

from cz3tools.biocore.trusted.events import ServiceQuery


class EbiQuery(ServiceQuery):
    """One read request to a service under www.ebi.ac.uk.

    Each service names itself on its own subclass:

    >>> ChemblTargetQuery().service
    'chembl'
    """


class QuickGoQuery(EbiQuery):
    """A request to the ``quickgo`` service."""

    service = "quickgo"


class QuickGoTermQuery(QuickGoQuery):
    """GO terms are looked up."""


class QuickGoAnnotationQuery(QuickGoQuery):
    """GO annotations of a gene product are searched or counted."""


class InterProQuery(EbiQuery):
    """A request to the ``interpro`` service."""

    service = "interpro"


class InterProEntryQuery(InterProQuery):
    """An InterPro entry is looked up."""


class InterProProteinQuery(InterProQuery):
    """The InterPro entries matching a protein are read."""


class ChemblQuery(EbiQuery):
    """A request to the ``chembl`` service."""

    service = "chembl"


class ChemblMoleculeQuery(ChemblQuery):
    """A ChEMBL molecule is looked up."""


class ChemblTargetQuery(ChemblQuery):
    """A ChEMBL target is looked up."""


class ChemblActivityQuery(ChemblQuery):
    """ChEMBL bioactivities are looked up, searched or counted."""
