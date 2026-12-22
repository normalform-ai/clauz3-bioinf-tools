"""Build RCSB queries, validate responses and project them into typed rows.

Every function raises :class:`StructureError` rather than returning a partial
or empty result for a request the service did not answer as asked. Floats are
scaled to integers because ``clauz3.Row`` fields are ``str``, ``int`` or
``bool`` only.
"""

from __future__ import annotations

import json
import re
from typing import Any

import clauz3

from cz3tools.pdb_alphafold.trusted.client import StructureError

PDB_ID = re.compile(r"[0-9][A-Za-z0-9]{3}")
ENTITY_ID = re.compile(r"[0-9][A-Za-z0-9]{3}_[1-9][0-9]*")
# https://www.uniprot.org/help/accession_numbers, plus an isoform suffix.
_UNIPROT = r"(?:[OPQ][0-9][A-Z0-9]{3}[0-9]|[A-NR-Z][0-9](?:[A-Z][A-Z0-9]{2}[0-9]){1,2})"
ACCESSION = re.compile(_UNIPROT)
ISOFORM = re.compile(_UNIPROT + r"(?:-[1-9][0-9]*)?")
MODEL_ID = re.compile(r"AF-[A-Z0-9]+(?:-[1-9][0-9]*)?-F[1-9][0-9]*")
SEQUENCE = re.compile(r"[A-Z]+")

FILE_SUFFIXES = {
    "cif": "model_v{version}.cif",
    "bcif": "model_v{version}.bcif",
    "pdb": "model_v{version}.pdb",
    "plddt": "confidence_v{version}.json",
    "pae": "predicted_aligned_error_v{version}.json",
}


class PdbEntry(clauz3.Row):
    """One PDB entry.

    ``methods`` joins experimental methods with ``"; "``. ``resolution_mA`` is
    the best reported resolution in thousandths of an angstrom (1.74 A is
    1740), or 0 when the entry has none (NMR, for example).
    """

    pdb_id: str
    title: str
    methods: str
    resolution_mA: int  # noqa: N815
    release_date: str
    polymer_entity_count: int


class PolymerEntity(clauz3.Row):
    """One distinct polymer in a PDB entry.

    ``chains`` (author chain ids) and ``uniprot_accessions`` are
    comma-separated; ``organisms`` is joined with ``"; "``. The last two are
    empty when RCSB records none.
    """

    entity_id: str
    description: str
    polymer_type: str
    sequence: str
    sequence_length: int
    chains: str
    uniprot_accessions: str
    organisms: str


class AlphaFoldModel(clauz3.Row):
    """One AlphaFold DB model; isoforms of an accession are separate models.

    ``mean_plddt_x100`` is the mean pLDDT times 100 (75.06 is 7506). ``gene``
    and ``organism`` are empty when AlphaFold DB records none. Pass
    ``model_id`` and ``version`` to ``alphafold_download``.
    """

    model_id: str
    version: int
    uniprot_accession: str
    gene: str
    organism: str
    sequence_start: int
    sequence_end: int
    mean_plddt_x100: int


def check_id(value: str, pattern: re.Pattern[str], kind: str) -> str:
    """Return ``value`` if all of it matches ``pattern``, else raise.

    >>> check_id("4HHB", PDB_ID, "PDB id")
    '4HHB'
    >>> [bool(ISOFORM.fullmatch(a)) for a in ("P04637", "P04637-9", "P53_HUMAN")]
    [True, True, False]
    >>> check_id("4HHB/../x", PDB_ID, "PDB id")
    Traceback (most recent call last):
    ...
    cz3tools.pdb_alphafold.trusted.client.StructureError: malformed PDB id '4HHB/../x'
    """
    if not pattern.fullmatch(value):
        raise StructureError(f"malformed {kind} {value!r}")
    return value


def model_file_name(model_id: str, version: int, file_type: str) -> str:
    """Return the AlphaFold DB file name for one model file.

    >>> model_file_name("AF-P04637-F1", 6, "pae")
    'AF-P04637-F1-predicted_aligned_error_v6.json'
    """
    check_id(model_id, MODEL_ID, "AlphaFold model id")
    if not 1 <= version <= 99:
        raise StructureError(f"AlphaFold model version {version} is not 1-99")
    return f"{model_id}-{FILE_SUFFIXES[file_type].format(version=version)}"


# -- RCSB search ---------------------------------------------------------------


def text_query(text: str) -> dict[str, Any]:
    """Query node: entries matching every word of ``text``."""
    return _terminal("full_text", {"value": text})


def uniprot_query(accession: str) -> dict[str, Any]:
    """Query node: entries with a polymer mapped to a UniProt accession."""
    check_id(accession, ACCESSION, "UniProt accession")
    prefix = "rcsb_polymer_entity_container_identifiers.reference_sequence_identifiers."
    wanted = {"database_accession": accession, "database_name": "UniProt"}
    nodes = [
        _terminal(
            "text",
            {"attribute": prefix + name, "operator": "exact_match", "value": value},
        )
        for name, value in wanted.items()
    ]
    return {"type": "group", "logical_operator": "and", "nodes": nodes}


def sequence_query(sequence: str, min_identity_percent: int) -> dict[str, Any]:
    """Query node: protein entities similar to ``sequence`` (E-value <= 0.1)."""
    check_id(sequence, SEQUENCE, "protein sequence")
    return _terminal(
        "sequence",
        {
            "value": sequence,
            "sequence_type": "protein",
            "identity_cutoff": min_identity_percent / 100,
            "evalue_cutoff": 0.1,
        },
    )


def _terminal(service: str, parameters: dict[str, Any]) -> dict[str, Any]:
    return {"type": "terminal", "service": service, "parameters": parameters}


def search_request(
    query: dict[str, Any], return_type: str, max_results: int
) -> dict[str, Any]:
    """Wrap a query node as a request for the first ``max_results`` hits.

    Computed models are excluded, so every hit is an experimental structure.
    """
    return {
        "query": query,
        "return_type": return_type,
        "request_options": {
            "paginate": {"start": 0, "rows": max_results},
            "results_content_type": ["experimental"],
        },
    }


def _json(body: bytes, source: str) -> Any:
    """Decode JSON; a malformed body raises ``json.JSONDecodeError``."""
    data = json.loads(body)
    if isinstance(data, dict) and ("error" in data or "message" in data):
        raise StructureError(
            f"{source} error: {data.get('error') or data.get('message')}"
        )
    return data


def search_count(body: bytes) -> int:
    """Return the total hit count; an empty body (HTTP 204) means no hits.

    >>> search_count(b""), search_count(b'{"total_count": 9261}')
    (0, 9261)
    """
    if not body:
        return 0
    data = _json(body, "RCSB search")
    count: int = _get(data, int, "RCSB search response", "total_count")
    if count < 0:
        raise StructureError("RCSB search returned a negative count")
    return count


def search_ids(body: bytes, pattern: re.Pattern[str], max_results: int) -> list[str]:
    """Return hit identifiers in RCSB's order; an empty body means no hits.

    >>> hits = b'{"total_count": 9, "result_set": [{"identifier": "4HHB"}]}'
    >>> search_ids(hits, PDB_ID, 5), search_ids(b"", PDB_ID, 5)
    (['4HHB'], [])
    """
    if not body:
        return []
    source = "RCSB search response"
    hits = _get(_json(body, "RCSB search"), list, source, "result_set")
    if len(hits) > max_results:
        raise StructureError(f"RCSB returned {len(hits)} hits for {max_results}")
    ids = [_get(hit, str, "RCSB search hit", "identifier") for hit in hits]
    return [check_id(value, pattern, "RCSB identifier") for value in ids]


# -- records -------------------------------------------------------------------


def _get(record: Any, kind: type | tuple[type, ...], source: str, *path: str) -> Any:
    """Return a required nested value of type ``kind``, or raise."""
    value = record
    for key in path:
        if not isinstance(value, dict) or key not in value:
            raise StructureError(f"{source} has no {'.'.join(path)}")
        value = value[key]
    if not isinstance(value, kind) or (kind is int and isinstance(value, bool)):
        raise StructureError(
            f"{source} {'.'.join(path)} has type {type(value).__name__}"
        )
    return value


def _check_same(found: str, wanted: str) -> None:
    if found != wanted.upper():
        raise StructureError(f"asked RCSB for {wanted}, got {found}")


def pdb_entry(body: bytes, pdb_id: str) -> PdbEntry:
    """Project an RCSB ``core/entry`` record."""
    data, source = _json(body, "RCSB entry"), f"PDB entry {pdb_id}"
    _check_same(_get(data, str, source, "rcsb_id"), pdb_id)
    methods = _get(data, list, source, "exptl")
    resolutions = _get(data, dict, source, "rcsb_entry_info").get("resolution_combined")
    released = _get(data, str, source, "rcsb_accession_info", "initial_release_date")
    return PdbEntry(
        pdb_id=data["rcsb_id"],
        title=_get(data, str, source, "struct", "title"),
        methods="; ".join(_get(m, str, source, "method") for m in methods),
        resolution_mA=round(min(resolutions) * 1000) if resolutions else 0,
        release_date=released[:10],
        polymer_entity_count=_get(
            data, int, source, "rcsb_entry_info", "polymer_entity_count"
        ),
    )


def polymer_entity(body: bytes, entity_id: str) -> PolymerEntity:
    """Project an RCSB ``core/polymer_entity`` record."""
    data, source = _json(body, "RCSB polymer entity"), f"PDB entity {entity_id}"
    _check_same(_get(data, str, source, "rcsb_id"), entity_id)
    ids = _get(data, dict, source, "rcsb_polymer_entity_container_identifiers")
    organisms = [
        _get(o, str, source, "ncbi_scientific_name")
        for o in data.get("rcsb_entity_source_organism") or []
        if "ncbi_scientific_name" in o
    ]
    poly = _get(data, dict, source, "entity_poly")
    return PolymerEntity(
        entity_id=data["rcsb_id"],
        description=_get(data, str, source, "rcsb_polymer_entity", "pdbx_description"),
        polymer_type=_get(poly, str, source, "rcsb_entity_polymer_type"),
        sequence=_get(poly, str, source, "pdbx_seq_one_letter_code_can"),
        sequence_length=_get(poly, int, source, "rcsb_sample_sequence_length"),
        chains=",".join(_get(ids, list, source, "auth_asym_ids")),
        uniprot_accessions=",".join(ids.get("uniprot_ids") or []),
        organisms="; ".join(dict.fromkeys(organisms)),
    )


def alphafold_models(body: bytes, max_models: int) -> list[AlphaFoldModel]:
    """Project AlphaFold DB prediction metadata, one row per model.

    More than ``max_models`` models is an error rather than a truncation.
    """
    data = _json(body, "AlphaFold DB")
    if not isinstance(data, list) or not data:
        raise StructureError("AlphaFold DB returned no list of predictions")
    if len(data) > max_models:
        raise StructureError(
            f"AlphaFold DB has {len(data)} models, more than max_models={max_models}"
        )
    return [_alphafold_model(record) for record in data]


def _alphafold_model(record: Any) -> AlphaFoldModel:
    source = "AlphaFold DB prediction"
    model_id = _get(record, str, source, "modelEntityId")
    plddt = _get(record, (int, float), source, "globalMetricValue")
    return AlphaFoldModel(
        model_id=check_id(model_id, MODEL_ID, "AlphaFold model id"),
        version=_get(record, int, source, "latestVersion"),
        uniprot_accession=_get(record, str, source, "uniprotAccession"),
        gene=record.get("gene") or "",
        organism=record.get("organismScientificName") or "",
        sequence_start=_get(record, int, source, "sequenceStart"),
        sequence_end=_get(record, int, source, "sequenceEnd"),
        mean_plddt_x100=round(plddt * 100),
    )
