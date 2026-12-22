import clauz3

from cz3tools.pdb_alphafold.trusted import contracts as structures
from cz3tools.pdb_alphafold.trusted.effects import (
    pdb_polymer_entity,
    pdb_search_sequence,
)


@clauz3.guarantee(structures.requests_at_most(3))
def main() -> None:
    for entity_id in pdb_search_sequence("VLSPADKTNVKAAWGKVGAHAGEYG", 90, 2):
        for entity in pdb_polymer_entity(entity_id):
            print(entity.entity_id, entity.uniprot_accessions)
