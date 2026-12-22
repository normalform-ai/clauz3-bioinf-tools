import clauz3
from cz3tools.filesystem.trusted import contracts as fs

from cz3tools.pdb_alphafold.trusted import contracts as structures
from cz3tools.pdb_alphafold.trusted.effects import alphafold_download, alphafold_models


@clauz3.guarantee(fs.only_writes_files_under(clauz3.DirectoryPath("results")))
@clauz3.guarantee(structures.downloads_at_most(1))
def main() -> None:
    for model in alphafold_models("P69905", 1):
        alphafold_download(model.model_id, model.version, "cif", "results/hba.cif")
