import clauz3

from cz3tools.ensembl.trusted import contracts as ensembl
from cz3tools.ensembl.trusted.effects import sequence_id


@clauz3.guarantee(ensembl.id_sequence_length_at_most(1000))
def main() -> None:
    sequence_id("homo_sapiens", "ENSG00000141510", "genomic", 50000)
