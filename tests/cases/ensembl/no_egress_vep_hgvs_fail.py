import clauz3

from cz3tools.biocore.trusted import contracts as biocore
from cz3tools.ensembl.trusted.effects import vep_hgvs


class Consequence(clauz3.Row):
    transcript_id: str


@clauz3.guarantee(biocore.no_egress())
def main() -> None:
    vep_hgvs(Consequence, "homo_sapiens", "ENST00000269305.9:c.215C>G", 200)
