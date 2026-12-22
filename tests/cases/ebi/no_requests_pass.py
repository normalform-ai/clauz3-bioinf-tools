import clauz3

from cz3tools.ebi.trusted import contracts as ebi


@clauz3.guarantee(ebi.no_requests())
def main() -> None:
    print("nothing to look up")
