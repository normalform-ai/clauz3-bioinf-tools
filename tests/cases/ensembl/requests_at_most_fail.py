import clauz3

from cz3tools.ensembl.trusted import contracts as ensembl
from cz3tools.ensembl.trusted.effects import lookup_symbol, sequence_id


class Gene(clauz3.Row):
    id: str
    display_name: str
    seq_region_name: str
    start: int
    end: int


@clauz3.guarantee(ensembl.requests_at_most(1))
def main() -> None:
    for gene in lookup_symbol(Gene, "homo_sapiens", "TP53"):
        print(gene.id)
    print(sequence_id("homo_sapiens", "ENST00000269305", "cds", 5000))
