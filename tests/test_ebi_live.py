"""Live smoke tests against EBI; run with ``just live`` (``pytest -m live``)."""

import pytest

from cz3tools.ebi.trusted.client import EbiError
from cz3tools.ebi.trusted.effects import (
    chembl_activities,
    chembl_activity,
    chembl_activity_count,
    chembl_molecule,
    chembl_target,
    interpro_entry,
    interpro_protein_matches,
    quickgo_annotation_count,
    quickgo_annotations,
    quickgo_terms,
)

pytestmark = pytest.mark.live


def test_quickgo() -> None:
    [obsolete, apoptosis] = quickgo_terms(["GO:0000005", "GO:0006915"])
    assert obsolete.is_obsolete
    assert (apoptosis.name, apoptosis.is_obsolete) == ("apoptotic process", False)
    assert quickgo_annotation_count("P04637", "biological_process") > 100
    rows = quickgo_annotations("P04637", "biological_process", 5)
    assert len(rows) == 5
    assert {row.symbol for row in rows} == {"TP53"}


def test_quickgo_unknown_term_is_refused() -> None:
    with pytest.raises(EbiError, match="unknown or merged"):
        quickgo_terms(["GO:9999999"])


def test_interpro() -> None:
    [entry] = interpro_entry("IPR011615")
    assert (entry.name, entry.type) == ("p53, DNA-binding domain", "domain")
    assert "PF00870" in entry.signatures.split(",")
    matches = interpro_protein_matches("P04637", 100)
    assert "IPR011615" in {match.accession for match in matches}


def test_interpro_unknown_entry_is_refused() -> None:
    with pytest.raises(EbiError, match="no data"):
        interpro_entry("IPR999999")


def test_chembl() -> None:
    [aspirin] = chembl_molecule("CHEMBL25")
    assert (aspirin.name, aspirin.formula) == ("ASPIRIN", "C9H8O4")
    [egfr] = chembl_target("CHEMBL203")
    assert egfr.uniprot_accessions == "P00533"
    [activity] = chembl_activity(31863)
    assert (activity.standard_type, activity.standard_units) == ("IC50", "nM")
    assert chembl_activity_count("target", "CHEMBL203", "IC50") > 1000
    assert len(chembl_activities("target", "CHEMBL203", "IC50", 3)) == 3


def test_chembl_wrong_record_kind_is_refused() -> None:
    with pytest.raises(EbiError, match="no data"):
        chembl_molecule("CHEMBL203")
