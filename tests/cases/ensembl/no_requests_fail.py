import clauz3

from cz3tools.ensembl.trusted import contracts as ensembl
from cz3tools.ensembl.trusted.effects import lookup_id


class Gene(clauz3.Row):
    id: str
    display_name: str
    seq_region_name: str
    start: int
    end: int


@clauz3.guarantee(ensembl.no_requests())
def main(lookup: bool) -> None:
    if lookup:
        lookup_id(Gene, "homo_sapiens", "ENSG00000141510")
