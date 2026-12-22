import clauz3

from cz3tools.ebi.trusted import contracts as ebi
from cz3tools.ebi.trusted.effects import quickgo_terms


@clauz3.guarantee(ebi.no_requests())
def main(lookup: bool) -> None:
    if lookup:
        quickgo_terms(["GO:0006915"])
