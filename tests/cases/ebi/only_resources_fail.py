import clauz3

from cz3tools.ebi.trusted import contracts as ebi
from cz3tools.ebi.trusted.effects import chembl_activities


@clauz3.guarantee(ebi.only_resources(["chembl/molecule", "chembl/target"]))
def main() -> None:
    chembl_activities("molecule", "CHEMBL25", "IC50", 10)
