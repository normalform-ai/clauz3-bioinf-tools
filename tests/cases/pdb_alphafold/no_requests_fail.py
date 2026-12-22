import clauz3

from cz3tools.pdb_alphafold.trusted import contracts as structures
from cz3tools.pdb_alphafold.trusted.effects import pdb_entry


@clauz3.guarantee(structures.no_requests())
def main(lookup: bool) -> None:
    if lookup:
        pdb_entry("4HHB")
