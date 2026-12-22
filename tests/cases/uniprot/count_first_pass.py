import clauz3

from cz3tools.uniprot.trusted import contracts as uniprot
from cz3tools.uniprot.trusted.effects import search, search_count


class Protein(clauz3.Row):
    accession: str
    gene_name: str
    length: int


@clauz3.guarantee(uniprot.requests_at_most(2))
@clauz3.guarantee(uniprot.search_results_at_most(50))
@clauz3.guarantee(uniprot.only_organisms([9606]))
@clauz3.guarantee(uniprot.only_reviewed_searches())
def main() -> None:
    total = search_count("gene_exact", "TP53", 9606, "reviewed")
    if total <= 50:
        for protein in search(Protein, "gene_exact", "TP53", 9606, "reviewed", 50):
            print(protein.accession, protein.gene_name, protein.length)
    else:
        print(total, "entries; too many to list")
