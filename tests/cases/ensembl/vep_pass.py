import clauz3

from cz3tools.ensembl.trusted import contracts as ensembl
from cz3tools.ensembl.trusted.effects import vep_hgvs, vep_region


class Consequence(clauz3.Row):
    gene_symbol: str
    transcript_id: str
    consequence_terms: str


@clauz3.guarantee(ensembl.variants_sent_at_most(2))
@clauz3.guarantee(ensembl.region_length_at_most(1))
def main() -> None:
    for hit in vep_hgvs(Consequence, "homo_sapiens", "ENST00000269305.9:c.215C>G", 200):
        print(hit.gene_symbol, hit.consequence_terms)
    # An insertion between two bases: start == end + 1.
    for hit in vep_region(
        Consequence, "homo_sapiens", "17", 7676155, 7676154, "TT", 200
    ):
        print(hit.transcript_id)
