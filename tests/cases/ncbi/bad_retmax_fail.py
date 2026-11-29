import clauz3

from cz3tools.ncbi.trusted import contracts as ncbi
from cz3tools.ncbi.trusted.effects import esearch


@clauz3.guarantee(ncbi.no_guarantees())
def main() -> None:
    esearch("gene", "TP53", 5000)
