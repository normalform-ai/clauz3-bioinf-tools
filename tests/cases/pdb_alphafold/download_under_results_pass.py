import clauz3
from cz3tools.filesystem.trusted import contracts as fs

from cz3tools.pdb_alphafold.trusted import contracts as structures
from cz3tools.pdb_alphafold.trusted.effects import alphafold_download


@clauz3.guarantee(fs.only_writes_files_under(clauz3.DirectoryPath("results")))
@clauz3.guarantee(structures.downloads_at_most(2))
@clauz3.guarantee(fs.writes_at_most(2))
def main() -> None:
    alphafold_download("AF-P04637-F1", 6, "cif", "results/tp53.cif")
    alphafold_download("AF-P04637-F1", 6, "pae", "results/tp53_pae.json")
