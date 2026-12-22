import clauz3

from cz3tools.ebi.trusted import contracts as ebi
from cz3tools.ebi.trusted.effects import chembl_activities


@clauz3.guarantee(ebi.no_guarantees())
def main() -> None:
    chembl_activities("assay", "CHEMBL674637", "any", 10)
