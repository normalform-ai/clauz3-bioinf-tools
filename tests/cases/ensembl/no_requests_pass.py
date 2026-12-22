import clauz3

from cz3tools.ensembl.trusted import contracts as ensembl


@clauz3.guarantee(ensembl.no_requests())
def main() -> None:
    print("nothing to look up")
