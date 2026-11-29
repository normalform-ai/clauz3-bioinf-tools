import clauz3

from cz3tools.ncbi.trusted import contracts as ncbi


@clauz3.guarantee(ncbi.no_requests())
def main() -> None:
    print("nothing to look up")
