import clauz3

from tools.ncbi.trusted import contracts as ncbi
from tools.ncbi.trusted.effects import esearch_count


@clauz3.guarantee(ncbi.no_requests())
def main(lookup: bool) -> None:
    if lookup:
        esearch_count("gene", "TP53")
