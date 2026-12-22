import clauz3

from cz3tools.pdb_alphafold.trusted import contracts as structures
from cz3tools.pdb_alphafold.trusted.effects import pdb_search_sequence


@clauz3.guarantee(structures.no_guarantees())
def main() -> None:
    pdb_search_sequence("VLSPADKTNVKAAWGKVGAHAGEYG", 101, 10)
