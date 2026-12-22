import clauz3
from cz3tools.filesystem.trusted import contracts as fs

from cz3tools.pdb_alphafold.trusted import contracts as structures
from cz3tools.pdb_alphafold.trusted.effects import alphafold_models


@clauz3.guarantee(structures.no_downloads())
@clauz3.guarantee(fs.read_only())
def main() -> None:
    for model in alphafold_models("P69905", 20):
        print(model.model_id, model.mean_plddt_x100)
