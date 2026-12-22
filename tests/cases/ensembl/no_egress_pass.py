import clauz3

from cz3tools.biocore.trusted import contracts as biocore
from cz3tools.ensembl.trusted.effects import (
    lookup_id,
    lookup_symbol,
    overlap_region,
    sequence_id,
    sequence_region,
)


class Feature(clauz3.Row):
    id: str


@clauz3.guarantee(biocore.no_egress())
def main() -> None:
    lookup_id(Feature, "homo_sapiens", "ENSG00000141510")
    lookup_symbol(Feature, "homo_sapiens", "TP53")
    sequence_id("homo_sapiens", "ENST00000269305", "cds", 5000)
    sequence_region("homo_sapiens", "17", 7676154, 7676254, 1)
    overlap_region(Feature, "homo_sapiens", "17", 7676154, 7676254, "gene", 10)
