import clauz3

from cz3tools.ncbi.trusted import contracts as ncbi
from cz3tools.ncbi.trusted.effects import esearch


@clauz3.guarantee(ncbi.only_databases(["gene"]))
def main() -> None:
    esearch("pubmed", "TP53", 5)
