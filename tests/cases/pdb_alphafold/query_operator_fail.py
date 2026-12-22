import clauz3

from cz3tools.pdb_alphafold.trusted import contracts as structures
from cz3tools.pdb_alphafold.trusted.effects import pdb_search_text


@clauz3.guarantee(structures.no_guarantees())
def main() -> None:
    pdb_search_text("hemoglobin | myoglobin", 10)
