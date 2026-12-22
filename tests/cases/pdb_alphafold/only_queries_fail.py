import clauz3

from cz3tools.pdb_alphafold.trusted import contracts as structures
from cz3tools.pdb_alphafold.trusted.effects import pdb_entry


@clauz3.guarantee(structures.only_queries(["4HHB"]))
def main(pdb_id: str) -> None:
    pdb_entry(pdb_id)
