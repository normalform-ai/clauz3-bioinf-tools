import clauz3

from cz3tools.pdb_alphafold.trusted import contracts as structures
from cz3tools.pdb_alphafold.trusted.effects import pdb_entry, pdb_search_uniprot


@clauz3.guarantee(structures.requests_at_most(4))
@clauz3.guarantee(structures.no_alphafold_requests())
def main() -> None:
    for pdb_id in pdb_search_uniprot("P04637", 3):
        for entry in pdb_entry(pdb_id):
            print(entry.pdb_id, entry.title, entry.resolution_mA)
