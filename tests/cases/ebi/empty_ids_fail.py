import clauz3

from cz3tools.ebi.trusted import contracts as ebi
from cz3tools.ebi.trusted.effects import quickgo_terms


@clauz3.guarantee(ebi.no_guarantees())
def main() -> None:
    quickgo_terms([])
