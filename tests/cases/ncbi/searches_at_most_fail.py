import clauz3

from cz3tools.ncbi.trusted import contracts as ncbi
from cz3tools.ncbi.trusted.effects import esearch, esearch_count


@clauz3.guarantee(ncbi.searches_at_most(1))
def main() -> None:
    if esearch_count("gene", "TP53") < 100:
        esearch("gene", "TP53", 100)
