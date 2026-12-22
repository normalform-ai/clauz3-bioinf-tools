import clauz3

from cz3tools.ebi.trusted import contracts as ebi
from cz3tools.ebi.trusted.effects import chembl_activities


@clauz3.guarantee(ebi.no_guarantees())
def main() -> None:
    chembl_activities("target", "CHEMBL203", "any", 5000)
