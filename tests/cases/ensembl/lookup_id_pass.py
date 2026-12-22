import clauz3

from cz3tools.ensembl.trusted import contracts as ensembl
from cz3tools.ensembl.trusted.effects import lookup_id


class Gene(clauz3.Row):
    id: str
    display_name: str
    seq_region_name: str
    start: int
    end: int


@clauz3.guarantee(ensembl.requests_at_most(1))
def main() -> None:
    for gene in lookup_id(Gene, "mus_musculus", "ENSMUSG00000059552"):
        print(gene.display_name, gene.seq_region_name, gene.start, gene.end)
