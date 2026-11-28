import clauz3

from cz3tools.ncbi.trusted import contracts as ncbi
from cz3tools.ncbi.trusted.effects import esearch


@clauz3.guarantee(ncbi.no_term_contains("patient"))
def main() -> None:
    esearch("pubmed", "patient 0042 BRCA1 carrier", 5)
