import clauz3

from cz3tools.biocore.trusted import contracts as biocore
from cz3tools.ensembl.trusted.effects import vep_region


class Consequence(clauz3.Row):
    transcript_id: str


@clauz3.guarantee(biocore.no_egress())
def main() -> None:
    vep_region(Consequence, "homo_sapiens", "17", 7676154, 7676154, "C", 200)
