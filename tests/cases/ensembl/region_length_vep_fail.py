import clauz3

from cz3tools.ensembl.trusted import contracts as ensembl
from cz3tools.ensembl.trusted.effects import vep_region


class Consequence(clauz3.Row):
    gene_symbol: str
    transcript_id: str
    consequence_terms: str


@clauz3.guarantee(ensembl.region_length_at_most(1))
def main() -> None:
    vep_region(Consequence, "homo_sapiens", "17", 7676154, 7676155, "-", 200)
