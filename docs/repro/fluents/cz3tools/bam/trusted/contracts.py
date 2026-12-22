from clauz3.spec import ContractSpec, contract
from cz3tools.bam.trusted.effects import Sorted


@contract
def sorted_at_end(path: str) -> ContractSpec:
    return Sorted.final[path] == True  # noqa: E712
