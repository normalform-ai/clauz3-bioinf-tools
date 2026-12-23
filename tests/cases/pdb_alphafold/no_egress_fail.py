import clauz3

from cz3tools.biocore.trusted import contracts as biocore
from cz3tools.pdb_alphafold.trusted.effects import pdb_search_sequence


@clauz3.guarantee(biocore.no_egress())
def main() -> None:
    pdb_search_sequence("MVLSPADKTNVKAAWGKVGA", 90, 5)
