import clauz3

from cz3tools.pdb_alphafold.trusted import contracts as structures
from cz3tools.pdb_alphafold.trusted.effects import pdb_entry


@clauz3.guarantee(structures.no_rcsb_requests())
def main() -> None:
    pdb_entry("4HHB")
