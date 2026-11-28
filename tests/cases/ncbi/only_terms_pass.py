import clauz3

from cz3tools.ncbi.trusted import contracts as ncbi
from cz3tools.ncbi.trusted.effects import esearch_count


@clauz3.guarantee(ncbi.only_terms(["TP53[sym] AND human[orgn]"]))
def main() -> None:
    print(esearch_count("gene", "TP53[sym] AND human[orgn]"))
