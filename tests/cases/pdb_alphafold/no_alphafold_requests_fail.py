import clauz3

from cz3tools.pdb_alphafold.trusted import contracts as structures
from cz3tools.pdb_alphafold.trusted.effects import alphafold_models


@clauz3.guarantee(structures.no_alphafold_requests())
def main() -> None:
    alphafold_models("P04637", 20)
