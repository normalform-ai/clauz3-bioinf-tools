import clauz3

from cz3tools.ebi.trusted import contracts as ebi
from cz3tools.ebi.trusted.effects import chembl_target


@clauz3.guarantee(ebi.only_services(["quickgo", "interpro"]))
def main() -> None:
    chembl_target("CHEMBL203")
