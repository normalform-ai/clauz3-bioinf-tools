import clauz3

from cz3tools.uniprot.trusted import contracts as uniprot
from cz3tools.uniprot.trusted.effects import get_entry, map_ids


class Protein(clauz3.Row):
    accession: str
    gene_name: str
    length: int


@clauz3.guarantee(uniprot.requests_at_most(4))
@clauz3.guarantee(uniprot.entries_at_most(3))
@clauz3.guarantee(uniprot.mapped_ids_per_request_at_most(1))
def main() -> None:
    for m in map_ids("Gene_Name", "UniProtKB-Swiss-Prot", ["TP53"], 9606, 3):
        if m.mapped:
            print(get_entry(Protein, m.target_id))
