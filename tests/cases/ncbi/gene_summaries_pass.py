import clauz3

from cz3tools.ncbi.trusted import contracts as ncbi
from cz3tools.ncbi.trusted.effects import esearch, esummary


class Gene(clauz3.Row):
    uid: str
    name: str
    description: str


@clauz3.guarantee(ncbi.only_databases(["gene"]))
@clauz3.guarantee(ncbi.requests_at_most(2))
@clauz3.guarantee(ncbi.ids_requested_at_most(20))
def main() -> None:
    ids = esearch("gene", "TP53[sym] AND human[orgn]", 20)
    if ids:
        for gene in esummary(Gene, "gene", list(ids)):
            print(gene.uid, gene.name, gene.description)
