import clauz3

from cz3tools.ncbi.trusted import contracts as ncbi
from cz3tools.ncbi.trusted.effects import esearch_count


@clauz3.guarantee(ncbi.only_terms(["TP53[sym] AND human[orgn]"]))
def main(symbol: str) -> None:
    print(esearch_count("gene", symbol + "[sym]"))
