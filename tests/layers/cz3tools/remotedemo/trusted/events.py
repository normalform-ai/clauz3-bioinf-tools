"""Events of a made-up remote service, for biocore's own proof cases."""

from cz3tools.biocore.trusted.events import Egress, ServiceQuery


class DemoQuery(ServiceQuery):
    service = "demo"


class DemoSequenceEgress(Egress):
    service = "demo"
    kind = "sequence"
