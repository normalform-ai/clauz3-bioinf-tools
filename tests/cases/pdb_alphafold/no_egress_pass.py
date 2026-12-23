import clauz3

from cz3tools.biocore.trusted import contracts as biocore
from cz3tools.pdb_alphafold.trusted.effects import (
    alphafold_download,
    alphafold_models,
    pdb_entry,
    pdb_polymer_entity,
    pdb_search_count,
    pdb_search_text,
    pdb_search_uniprot,
)


@clauz3.guarantee(biocore.no_egress())
def main() -> None:
    pdb_search_count("hemoglobin")
    pdb_search_text("hemoglobin", 5)
    pdb_search_uniprot("P69905", 5)
    pdb_entry("4HHB")
    pdb_polymer_entity("4HHB_1")
    alphafold_models("P69905", 1)
    alphafold_download("AF-P69905-F1", 6, "cif", "results/hba.cif")
