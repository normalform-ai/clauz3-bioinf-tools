import clauz3

from cz3tools.uniprot.trusted import contracts as uniprot
from cz3tools.uniprot.trusted.effects import map_ids


@clauz3.guarantee(uniprot.no_guarantees())
def main() -> None:
    map_ids("PDB", "UniProtKB", ["1TUP"], 9606, 10)
