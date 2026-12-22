import clauz3

from cz3tools.pdb_alphafold.trusted import contracts as structures
from cz3tools.pdb_alphafold.trusted.effects import pdb_search_count, pdb_search_text


@clauz3.guarantee(structures.requests_at_most(2))
@clauz3.guarantee(structures.search_page_at_most(50))
@clauz3.guarantee(structures.no_alphafold_requests())
def main() -> None:
    total = pdb_search_count("zebrafish hemoglobin")
    if total <= 50:
        print(pdb_search_text("zebrafish hemoglobin", 50))
    else:
        print(total, "entries; too many to list")
