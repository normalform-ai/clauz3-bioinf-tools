import clauz3

from cz3tools.pdb_alphafold.trusted import contracts as structures


@clauz3.guarantee(structures.no_requests())
def main() -> None:
    print("nothing to look up")
