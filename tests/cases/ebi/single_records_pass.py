import clauz3

from cz3tools.ebi.trusted import contracts as ebi
from cz3tools.ebi.trusted.effects import (
    chembl_activity,
    chembl_molecule,
    chembl_target,
    interpro_entry,
    quickgo_terms,
)


@clauz3.guarantee(ebi.requests_at_most(5))
@clauz3.guarantee(ebi.service_requests_at_most("chembl", 3))
def main() -> None:
    molecules = chembl_molecule("CHEMBL25")
    targets = chembl_target("CHEMBL203")
    activities = chembl_activity(31863)
    entries = interpro_entry("IPR011615")
    terms = quickgo_terms(["GO:0006915", "GO:0008150"])
    assert len(molecules) == 1
    assert len(targets) == 1
    assert len(activities) == 1
    assert len(entries) == 1
    assert len(terms) == 2
