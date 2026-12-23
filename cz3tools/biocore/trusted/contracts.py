"""Policies that hold across every library declaring biocore events.

They cover only effects that declare a biocore event. A library that contacts
a service without declaring one (such as ``stdlib:web_fetch``) is invisible
here. As with any event, Clauz3 refuses a contract when no selected library
performs the event it is about, because it would hold vacuously.
"""

from dataclasses import dataclass
from typing import Any

from clauz3.events import EventRelation, performed
from clauz3.spec import ContractSpec, Relation, contract
from clauz3.spec import no_guarantees as core_no_guarantees

from cz3tools.biocore.trusted.events import Compute, Egress, ServiceEvent


@dataclass(frozen=True)
class _OtherServices(Relation):
    """The service events of calls that involve a service not in ``services``.

    ``service`` is a class attribute, which a relation lambda cannot read, so
    the calls are selected here. ``ServiceEvent`` supplies the facts, and with
    them Clauz3's refusals of unresolved calls and unperformed events.
    """

    services: tuple[str, ...]
    fields = frozenset()

    def describe(self) -> str:
        return f"calls to services outside {self.services!r}"

    def facts(self, ctx: Any) -> list[Any]:
        facts = EventRelation(ServiceEvent).facts(ctx)
        return [fact for fact in facts if self.excludes(fact.qualified_name)]

    def excludes(self, qualified_name: str) -> bool:
        """Whether the named effect declares a service that is not listed."""
        declared = (type(event) for event in performed(qualified_name))
        return any(
            event.service not in self.services
            for event in declared
            if hasattr(event, "service")
        )


@contract(description="No restrictions are imposed on services or data egress.")
def no_guarantees() -> ContractSpec:
    """Impose no biocore restrictions; other guarantees still apply."""
    return core_no_guarantees()


@contract(description="Only the remote services {services} are contacted.")
def only_services(services: list[str]) -> ContractSpec:
    """Guarantee every declared query, egress or charge involves a listed service.

    Services are the names libraries declare, such as ``"ncbi"``, not hosts.
    """
    return _OtherServices(tuple(services)).empty()


@contract(description="No remote service is contacted by bioinformatics tools.")
def no_remote_calls() -> ContractSpec:
    """Guarantee no declared query, egress or charge on any service."""
    return ServiceEvent.empty()


@contract(description="No bioinformatics tool sends user data to a remote service.")
def no_egress() -> ContractSpec:
    """Guarantee no declared ``Egress``: no sequence, variant list or file leaves.

    Search terms and record ids are not egress; to exclude those as well, use
    ``no_remote_calls``.
    """
    return Egress.empty()


@contract(description="Each bioinformatics tool uses at most {count} threads.")
def threads_at_most(count: int) -> ContractSpec:
    """Bound the threads of each tool run on this machine, not their total."""
    return Compute.all(lambda e: e.threads <= count)
