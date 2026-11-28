import clauz3

from cz3tools.ncbi.trusted import contracts as ncbi
from cz3tools.ncbi.trusted.effects import esearch


@clauz3.guarantee(ncbi.search_page_at_most(100))
def main() -> None:
    esearch("gene", "kinase", 500)
