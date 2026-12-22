import clauz3

from cz3tools.pdb_alphafold.trusted import contracts as structures
from cz3tools.pdb_alphafold.trusted.effects import alphafold_download


@clauz3.guarantee(structures.downloads_at_most(1))
def main() -> None:
    alphafold_download("AF-P04637-F1", 6, "cif", "results/a.cif")
    alphafold_download("AF-P04637-F1", 6, "pdb", "results/a.pdb")
