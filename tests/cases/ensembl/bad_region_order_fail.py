import clauz3

from cz3tools.ensembl.trusted import contracts as ensembl
from cz3tools.ensembl.trusted.effects import overlap_region


class Gene(clauz3.Row):
    id: str


@clauz3.guarantee(ensembl.no_guarantees())
def main() -> None:
    overlap_region(Gene, "homo_sapiens", "17", 7676100, 7676000, "gene", 10)
