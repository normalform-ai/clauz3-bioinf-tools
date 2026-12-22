import clauz3

from cz3tools.uniprot.trusted import contracts as uniprot
from cz3tools.uniprot.trusted.effects import search


class Protein(clauz3.Row):
    accession: str
    gene_name: str
    length: int


@clauz3.guarantee(uniprot.only_accessions(["P04637"]))
def main() -> None:
    search(Protein, "gene_exact", "TP53", 9606, "reviewed", 5)
