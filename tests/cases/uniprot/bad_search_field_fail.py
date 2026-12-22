import clauz3

from cz3tools.uniprot.trusted import contracts as uniprot
from cz3tools.uniprot.trusted.effects import search_count


@clauz3.guarantee(uniprot.no_guarantees())
def main() -> None:
    search_count("query", "TP53", 9606, "any")
