import clauz3

from cz3tools.ncbi.trusted import contracts as ncbi
from cz3tools.ncbi.trusted.effects import efetch, esearch


@clauz3.guarantee(ncbi.no_guarantees())
def main() -> None:
    ids = esearch("gene", "TP53", 5)
    esummary_ids = list(ids)
    print(efetch("gene", esummary_ids, "xml", "xml"))
