import clauz3

from cz3tools.uniprot.trusted import contracts as uniprot


@clauz3.guarantee(uniprot.no_requests())
def main() -> None:
    print("nothing to look up")
