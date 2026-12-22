"""Live smoke tests against RCSB and AlphaFold DB; run with ``just live``."""

from pathlib import Path

import pytest

from cz3tools.pdb_alphafold.trusted import effects
from cz3tools.pdb_alphafold.trusted.client import StructureError

pytestmark = pytest.mark.live

HBA = "VLSPADKTNVKAAWGKVGAHAGEYGAEALERMFLSFPTTKTYFPHF"


def test_search() -> None:
    assert effects.pdb_search_count("hemoglobin") > 1000
    assert effects.pdb_search_count("zzqxnonsense") == 0
    assert len(effects.pdb_search_text("hemoglobin", 3)) == 3
    assert effects.pdb_search_text("zzqxnonsense", 3) == []
    assert len(effects.pdb_search_uniprot("P04637", 5)) == 5
    assert len(effects.pdb_search_sequence(HBA, 90, 5)) == 5


def test_records() -> None:
    [entry] = effects.pdb_entry("4HHB")
    assert (entry.methods, entry.resolution_mA) == ("X-RAY DIFFRACTION", 1740)
    [nmr] = effects.pdb_entry("1D3Z")
    assert nmr.resolution_mA == 0
    [entity] = effects.pdb_polymer_entity("4HHB_1")
    assert (entity.uniprot_accessions, entity.chains) == ("P69905", "A,C")
    with pytest.raises(StructureError, match="HTTP 404"):
        effects.pdb_entry("0AAA")


def test_alphafold(tmp_path: Path) -> None:
    [model] = effects.alphafold_models("P69905", 5)
    assert (model.model_id, model.gene) == ("AF-P69905-F1", "HBA1")
    for file_type in ("cif", "bcif", "pdb", "plddt", "pae"):
        path = tmp_path / file_type
        size = effects.alphafold_download(
            model.model_id, model.version, file_type, str(path)
        )
        assert path.stat().st_size == size
    assert (tmp_path / "cif").read_text().startswith("data_AF-P69905-F1")
    with pytest.raises(StructureError, match="HTTP 404"):
        effects.alphafold_download(model.model_id, 99, "cif", str(tmp_path / "no"))
    assert not (tmp_path / "no").exists()
    with pytest.raises(StructureError, match="more than max_models"):
        effects.alphafold_models("P04637", 1)
