import clauz3

from cz3tools.pdb_alphafold.trusted import contracts as structures
from cz3tools.pdb_alphafold.trusted.effects import alphafold_download, alphafold_models


@clauz3.guarantee(structures.only_queries(["P69905", "AF-P69905-F1"]))
@clauz3.guarantee(structures.no_rcsb_requests())
def main() -> None:
    alphafold_models("P69905", 5)
    alphafold_download("AF-P69905-F1", 6, "cif", "results/hba.cif")
