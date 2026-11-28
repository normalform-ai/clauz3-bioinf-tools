import clauz3

from cz3tools.ncbi.trusted import contracts as ncbi
from cz3tools.ncbi.trusted.effects import efetch


@clauz3.guarantee(ncbi.ids_per_request_at_most(1))
def main() -> None:
    efetch("nuccore", ["NM_000546.6", "NM_007294.4"], "fasta", "text")
