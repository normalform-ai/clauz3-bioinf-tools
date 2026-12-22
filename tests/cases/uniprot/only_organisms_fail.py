import clauz3

from cz3tools.uniprot.trusted import contracts as uniprot
from cz3tools.uniprot.trusted.effects import search_count


@clauz3.guarantee(uniprot.only_organisms([9606]))
def main() -> None:
    search_count("gene_exact", "Trp53", 10090, "reviewed")
