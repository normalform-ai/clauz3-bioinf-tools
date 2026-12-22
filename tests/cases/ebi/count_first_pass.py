import clauz3

from cz3tools.ebi.trusted import contracts as ebi
from cz3tools.ebi.trusted.effects import chembl_activities, chembl_activity_count


@clauz3.guarantee(ebi.only_resources(["chembl/activity"]))
@clauz3.guarantee(ebi.service_requests_at_most("chembl", 2))
@clauz3.guarantee(ebi.rows_per_request_at_most(500))
def main() -> None:
    total = chembl_activity_count("target", "CHEMBL203", "Kd")
    if total <= 500:
        for row in chembl_activities("target", "CHEMBL203", "Kd", 500):
            print(row.molecule_chembl_id, row.standard_value, row.standard_units)
    else:
        print(total, "activities; too many to list")
