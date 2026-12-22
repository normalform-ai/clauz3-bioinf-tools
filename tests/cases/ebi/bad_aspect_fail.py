import clauz3

from cz3tools.ebi.trusted import contracts as ebi
from cz3tools.ebi.trusted.effects import quickgo_annotations


@clauz3.guarantee(ebi.no_guarantees())
def main() -> None:
    quickgo_annotations("P04637", "function", 10)
