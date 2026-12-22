import clauz3

from cz3tools.ebi.trusted import contracts as ebi
from cz3tools.ebi.trusted.effects import quickgo_annotations


@clauz3.guarantee(ebi.rows_per_request_at_most(50))
def main() -> None:
    quickgo_annotations("P04637", "any", 200)
