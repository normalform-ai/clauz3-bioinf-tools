import clauz3

from cz3tools.ensembl.trusted import contracts as ensembl
from cz3tools.ensembl.trusted.effects import sequence_id


@clauz3.guarantee(ensembl.no_guarantees())
def main() -> None:
    sequence_id("homo_sapiens", "ENST00000269305", "fasta", 1000)
