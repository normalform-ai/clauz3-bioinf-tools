import clauz3

from cz3tools.ebi.trusted import contracts as ebi
from cz3tools.ebi.trusted.effects import chembl_activity_count


@clauz3.guarantee(ebi.no_guarantees())
def main() -> None:
    chembl_activity_count("target", "CHEMBL203", "ic50")
