import clauz3
from cz3tools.filesystem.trusted import contracts as fs

from cz3tools.pdb_alphafold.trusted.effects import alphafold_download


@clauz3.guarantee(fs.read_only())
def main() -> None:
    alphafold_download("AF-P04637-F1", 6, "cif", "results/tp53.cif")
