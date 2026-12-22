import clauz3

from cz3tools.ebi.trusted import contracts as ebi
from cz3tools.ebi.trusted.effects import interpro_protein_matches, quickgo_annotations


@clauz3.guarantee(ebi.only_services(["quickgo", "interpro"]))
@clauz3.guarantee(ebi.requests_at_most(2))
@clauz3.guarantee(ebi.rows_per_request_at_most(100))
@clauz3.guarantee(ebi.only_proteins(["P04637"]))
def main() -> None:
    for match in interpro_protein_matches("P04637", 100):
        print(match.accession, match.type, match.start, match.end)
    for row in quickgo_annotations("P04637", "molecular_function", 50):
        print(row.qualifier, row.go_id, row.go_name)
