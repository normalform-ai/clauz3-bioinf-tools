import clauz3

from cz3tools.ensembl.trusted import contracts as ensembl
from cz3tools.ensembl.trusted.effects import overlap_region


class Gene(clauz3.Row):
    id: str
    display_name: str
    seq_region_name: str
    start: int
    end: int


@clauz3.guarantee(ensembl.region_length_at_most(100))
def main() -> None:
    overlap_region(Gene, "homo_sapiens", "17", 7676000, 7676100, "gene", 10)
