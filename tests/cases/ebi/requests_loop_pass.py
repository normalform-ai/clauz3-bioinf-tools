import clauz3

from cz3tools.ebi.trusted import contracts as ebi
from cz3tools.ebi.trusted.effects import interpro_entry, interpro_protein_matches


@clauz3.guarantee(ebi.requests_at_most(4))
def main() -> None:
    for match in interpro_protein_matches("P04637", 3):
        print(len(interpro_entry(match.accession)))
