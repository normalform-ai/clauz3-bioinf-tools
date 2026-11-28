import clauz3

from cz3tools.ncbi.trusted import contracts as ncbi
from cz3tools.ncbi.trusted.effects import elink


@clauz3.guarantee(ncbi.only_databases(["gene"]))
def main() -> None:
    elink("gene", "pubmed", "gene_pubmed", "7157", 100)
