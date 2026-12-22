"""Mock effects covering what ncbi does not: a second service, and egress."""

import clauz3
from clauz3.events import performs
from cz3tools.remotedemo.trusted.events import DemoQuery, DemoSequenceEgress

from cz3tools.biocore.trusted.events import SequenceAlignment, ServiceQuery


@clauz3.trusted
@performs(lambda: DemoQuery())
def lookup(entry: str) -> None:
    """Read from the demo service."""
    raise NotImplementedError


@clauz3.trusted
@performs(lambda: [DemoQuery(), DemoSequenceEgress(), SequenceAlignment()])
def align_remotely(sequence: str, database: str) -> None:
    """Send a sequence to the demo service and align it there."""
    raise NotImplementedError


@clauz3.trusted
@performs(lambda: ServiceQuery())
def unnamed_service(entry: str) -> None:
    """Perform the base event, naming no service."""
    raise NotImplementedError
