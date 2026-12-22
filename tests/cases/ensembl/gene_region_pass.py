import clauz3

from cz3tools.ensembl.trusted import contracts as ensembl
from cz3tools.ensembl.trusted.effects import lookup_symbol, overlap_region


class Gene(clauz3.Row):
    id: str
    display_name: str
    seq_region_name: str
    start: int
    end: int


@clauz3.guarantee(ensembl.only_species(["homo_sapiens"]))
@clauz3.guarantee(ensembl.requests_at_most(2))
@clauz3.guarantee(ensembl.region_length_at_most(100000))
@clauz3.guarantee(ensembl.no_variants_sent())
def main() -> None:
    for gene in lookup_symbol(Gene, "homo_sapiens", "TP53"):
        if 1 <= gene.start and gene.start <= gene.end:
            if gene.end - gene.start < 100000:
                for near in overlap_region(
                    Gene,
                    "homo_sapiens",
                    "17",
                    gene.start,
                    gene.end,
                    "gene",
                    50,
                ):
                    print(near.id)
