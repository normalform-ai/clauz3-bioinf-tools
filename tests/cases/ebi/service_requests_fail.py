import clauz3

from cz3tools.ebi.trusted import contracts as ebi
from cz3tools.ebi.trusted.effects import chembl_molecule, chembl_target


@clauz3.guarantee(ebi.service_requests_at_most("chembl", 1))
def main() -> None:
    chembl_molecule("CHEMBL25")
    chembl_target("CHEMBL203")
