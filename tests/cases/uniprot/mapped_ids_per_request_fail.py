import clauz3

from cz3tools.uniprot.trusted import contracts as uniprot
from cz3tools.uniprot.trusted.effects import map_ids


@clauz3.guarantee(uniprot.mapped_ids_per_request_at_most(1))
def main() -> None:
    map_ids("UniProtKB_AC-ID", "GeneID", ["P04637", "Q00987"], 0, 10)
