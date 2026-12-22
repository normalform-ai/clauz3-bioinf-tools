import clauz3

from cz3tools.ensembl.trusted import contracts as ensembl
from cz3tools.ensembl.trusted.effects import vep_hgvs


class Consequence(clauz3.Row):
    gene_symbol: str
    transcript_id: str
    consequence_terms: str


@clauz3.guarantee(ensembl.no_variants_sent())
def main(hgvs: str) -> None:
    if 0 < len(hgvs) and len(hgvs) <= 500:
        vep_hgvs(Consequence, "homo_sapiens", hgvs, 200)
