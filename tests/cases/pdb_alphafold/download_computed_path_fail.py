import clauz3
from cz3tools.filesystem.trusted import contracts as fs

from cz3tools.pdb_alphafold.trusted.effects import alphafold_download


@clauz3.guarantee(fs.only_writes_files_under(clauz3.DirectoryPath("results")))
def main(name: str) -> None:
    if name:
        alphafold_download("AF-P04637-F1", 6, "cif", name)
