import clauz3

from cz3tools.ensembl.trusted import contracts as ensembl
from cz3tools.ensembl.trusted.effects import sequence_region


@clauz3.guarantee(ensembl.region_length_at_most(100))
def main() -> None:
    sequence_region("homo_sapiens", "17", 7676000, 7676100, 1)
