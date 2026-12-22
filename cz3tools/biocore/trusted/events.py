"""Events shared by every bioinformatics library.

Two hierarchies. **Service events** say which remote service a call involves
and what it does there. **Operations** say what kind of analysis a call
performs, following the EDAM ontology (https://edamontology.org), so a policy
over a class covers every tool that performs it or a subclass::

    ServiceEvent               a call involves remote service ``service``
    ├── ServiceQuery               records are read from it
    ├── Egress                     user data of some ``kind`` is sent to it
    └── Spend(amount)              it charges money

    Compute(threads)           a tool runs on this machine

    Operation                  EDAM operation_0004
    ├── Alignment                  ├── Indexing
    │   └── SequenceAlignment      │   └── GenomeIndexing
    ├── Mapping                    ├── DataHandling
    │   └── ReadMapping            │   ├── Sorting
    ├── Calculation                │   ├── Filtering
    │   └── StatisticalCalculation │   └── DataRetrieval
    └── Analysis
        └── VariantCalling

A domain names its service once, on its own subclass::

    class EntrezQuery(ServiceQuery):
        service = "ncbi"
        db: str

``service``, ``kind``, ``tool`` and ``edam`` are class attributes, not event
fields: Clauz3 only lets a field hold a parameter of the trusted function, and
none of these is an argument. Relation lambdas therefore cannot read them; use
the contracts in ``contracts.py``, or query the subclass itself.
"""

from typing import ClassVar

from clauz3.events import Event

EDAM = "http://edamontology.org/"


class ServiceEvent(Event):
    """A call involves the remote service named by the class.

    A class that leaves ``service`` empty is refused by ``only_services``.
    """

    service: ClassVar[str] = ""


class ServiceQuery(ServiceEvent):
    """Records are read from the service.

    What is read depends on the service, so it belongs to the subclass: a field
    when the effect takes it as an argument (``db: str`` for Entrez), otherwise
    a further subclass per database or endpoint.
    """


class Egress(ServiceEvent):
    """User data leaves this machine for the service.

    ``kind`` says what leaves, e.g. ``"sequence"`` or ``"variants"``. Search
    terms and record ids sent by a ``ServiceQuery`` are not declared as egress.
    """

    kind: ClassVar[str] = ""


class Spend(ServiceEvent):
    """The service charges up to ``amount`` US cents."""

    amount: int


class Compute(Event):
    """The program named by ``tool`` runs on this machine with ``threads`` threads."""

    tool: ClassVar[str] = ""
    threads: int


class Operation(Event):
    """Any EDAM operation: http://edamontology.org/operation_0004.

    Subclass relations are EDAM's, with intermediate classes left out until a
    library needs them.

    >>> issubclass(SequenceAlignment, Alignment)
    True
    >>> Sorting.edam
    'http://edamontology.org/operation_3802'
    """

    edam: ClassVar[str] = EDAM + "operation_0004"


class Alignment(Operation):
    """Alignment: http://edamontology.org/operation_2928."""

    edam = EDAM + "operation_2928"


class SequenceAlignment(Alignment):
    """Sequence alignment: http://edamontology.org/operation_0292."""

    edam = EDAM + "operation_0292"


class Mapping(Operation):
    """Mapping: http://edamontology.org/operation_2429."""

    edam = EDAM + "operation_2429"


class ReadMapping(Mapping):
    """Read mapping: http://edamontology.org/operation_3198.

    EDAM does not place this under Alignment. A read mapper that aligns, such
    as BWA, performs both ``ReadMapping`` and ``SequenceAlignment``.
    """

    edam = EDAM + "operation_3198"


class Indexing(Operation):
    """Indexing of a data file: http://edamontology.org/operation_0227."""

    edam = EDAM + "operation_0227"


class GenomeIndexing(Indexing):
    """Genome indexing: http://edamontology.org/operation_3211."""

    edam = EDAM + "operation_3211"


class DataHandling(Operation):
    """Data handling: http://edamontology.org/operation_2409."""

    edam = EDAM + "operation_2409"


class Sorting(DataHandling):
    """Sorting: http://edamontology.org/operation_3802."""

    edam = EDAM + "operation_3802"


class Filtering(DataHandling):
    """Filtering: http://edamontology.org/operation_3695."""

    edam = EDAM + "operation_3695"


class DataRetrieval(DataHandling):
    """Data retrieval: http://edamontology.org/operation_2422."""

    edam = EDAM + "operation_2422"


class Calculation(Operation):
    """Calculation: http://edamontology.org/operation_3438."""

    edam = EDAM + "operation_3438"


class StatisticalCalculation(Calculation):
    """Statistical calculation: http://edamontology.org/operation_2238."""

    edam = EDAM + "operation_2238"


class Analysis(Operation):
    """Analysis: http://edamontology.org/operation_2945."""

    edam = EDAM + "operation_2945"


class VariantCalling(Analysis):
    """Variant calling: http://edamontology.org/operation_3227."""

    edam = EDAM + "operation_3227"
