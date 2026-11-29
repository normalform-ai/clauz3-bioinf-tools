import clauz3

from cz3tools.ncbi.trusted import contracts as ncbi
from cz3tools.ncbi.trusted.effects import efetch, esearch


@clauz3.guarantee(ncbi.ids_requested_at_most(10))
def main() -> None:
    ids = esearch("protein", "insulin human", 20)
    if ids:
        print(efetch("protein", list(ids), "fasta", "text"))
