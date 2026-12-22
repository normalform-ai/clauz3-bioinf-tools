import clauz3

from cz3tools.uniprot.trusted import contracts as uniprot
from cz3tools.uniprot.trusted.effects import search


class Protein(clauz3.Row):
    accession: str
    gene_name: str
    length: int


@clauz3.guarantee(uniprot.search_results_at_most(50))
def main() -> None:
    search(Protein, "gene_exact", "TP53", 9606, "reviewed", 30)
    search(Protein, "gene_exact", "TP53", 9606, "reviewed", 30)
