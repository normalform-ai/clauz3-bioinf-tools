import clauz3

from cz3tools.uniprot.trusted import contracts as uniprot
from cz3tools.uniprot.trusted.effects import search_count


@clauz3.guarantee(uniprot.no_value_contains("patient"))
def main() -> None:
    search_count("protein_name", "insulin receptor", 9606, "any")
