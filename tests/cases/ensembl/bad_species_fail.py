import clauz3

from cz3tools.ensembl.trusted import contracts as ensembl
from cz3tools.ensembl.trusted.effects import lookup_symbol


class Gene(clauz3.Row):
    id: str
    display_name: str
    seq_region_name: str
    start: int
    end: int


@clauz3.guarantee(ensembl.no_guarantees())
def main() -> None:
    lookup_symbol(Gene, "human", "TP53")
