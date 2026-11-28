import clauz3

from cz3tools.ncbi.trusted import contracts as ncbi
from cz3tools.ncbi.trusted.effects import elink


@clauz3.guarantee(ncbi.no_guarantees())
def main() -> None:
    elink("gene", "pubmed", "protein_pubmed", "7157", 10)
