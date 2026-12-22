import clauz3

from cz3tools.uniprot.trusted import contracts as uniprot
from cz3tools.uniprot.trusted.effects import get_entry


class Protein(clauz3.Row):
    accession: str
    gene_name: str
    length: int


@clauz3.guarantee(uniprot.only_accessions(["P04637", "Q00987"]))
@clauz3.guarantee(uniprot.entries_at_most(2))
def main() -> None:
    for accession in ["P04637", "Q00987"]:
        for protein in get_entry(Protein, accession):
            print(protein.gene_name, protein.length)
