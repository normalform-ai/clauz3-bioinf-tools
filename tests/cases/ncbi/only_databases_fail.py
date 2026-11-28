import clauz3

from tools.ncbi.trusted import contracts as ncbi
from tools.ncbi.trusted.effects import esearch


@clauz3.guarantee(ncbi.only_databases(["gene"]))
def main() -> None:
    esearch("pubmed", "TP53", 5)
