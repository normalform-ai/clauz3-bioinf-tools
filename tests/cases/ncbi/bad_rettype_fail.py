import clauz3

from tools.ncbi.trusted import contracts as ncbi
from tools.ncbi.trusted.effects import efetch


@clauz3.guarantee(ncbi.no_guarantees())
def main() -> None:
    efetch("nuccore", ["NM_000546.6"], "fastq", "text")
