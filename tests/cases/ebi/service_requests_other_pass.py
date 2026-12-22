import clauz3

from cz3tools.ebi.trusted import contracts as ebi
from cz3tools.ebi.trusted.effects import chembl_molecule, quickgo_terms


@clauz3.guarantee(ebi.service_requests_at_most("chembl", 1))
def main() -> None:
    chembl_molecule("CHEMBL25")
    quickgo_terms(["GO:0006915"])
