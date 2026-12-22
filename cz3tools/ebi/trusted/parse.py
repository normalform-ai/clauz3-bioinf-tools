"""Validate identifiers and EBI responses, and project them into rows.

Every function raises :class:`EbiError` rather than returning a partial or
mismatched result. Records are checked against the identifiers and filters that
were requested, so an answer to a different question is an error.
"""

from __future__ import annotations

import json
import re
from typing import Any

from cz3tools.ebi.trusted.client import EbiError
from cz3tools.ebi.trusted.rows import (
    Activity,
    GoAnnotation,
    GoTerm,
    InterProEntry,
    InterProMatch,
    Molecule,
    Target,
)

GO_ID = re.compile(r"GO:[0-9]{7}")
INTERPRO_ID = re.compile(r"IPR[0-9]{6}")
CHEMBL_ID = re.compile(r"CHEMBL[0-9]+")
# https://www.uniprot.org/help/accession_numbers
UNIPROT_ACCESSION = re.compile(
    r"[OPQ][0-9][A-Z0-9]{3}[0-9]|[A-NR-Z][0-9](?:[A-Z][A-Z0-9]{2}[0-9]){1,2}"
)


def check_id(value: str, pattern: re.Pattern[str]) -> None:
    """Raise unless ``value`` matches ``pattern`` in full.

    >>> check_id("P04637", UNIPROT_ACCESSION)
    >>> check_id("CHEMBL25/../x", CHEMBL_ID)
    Traceback (most recent call last):
    ...
    cz3tools.ebi.trusted.client.EbiError: malformed id 'CHEMBL25/../x'
    """
    if not pattern.fullmatch(value):
        raise EbiError(f"malformed id {value!r}")


def check_go_ids(ids: list[str]) -> None:
    """Raise if any GO id is malformed or repeated.

    >>> check_go_ids(["GO:0006915", "GO:0006915"])
    Traceback (most recent call last):
    ...
    cz3tools.ebi.trusted.client.EbiError: duplicate ids in request
    """
    for value in ids:
        check_id(value, GO_ID)
    if len(set(ids)) != len(ids):
        raise EbiError("duplicate ids in request")


def _json(body: bytes) -> dict[str, Any]:
    try:
        data = json.loads(body)
    except ValueError as error:
        raise EbiError("response is not valid JSON") from error
    if not isinstance(data, dict):
        raise EbiError("response is not a JSON object")
    # Error envelopes: QuickGO "messages", InterPro "detail"/"Error",
    # ChEMBL "error_message".
    for key in ("messages", "detail", "Error", "error", "error_message"):
        if data.get(key):
            raise EbiError(f"service error: {data[key]}")
    return data


def _get(record: Any, key: str, *kinds: type) -> Any:
    """Return ``record[key]``, refusing a missing key or unexpected type."""
    if not isinstance(record, dict) or key not in record:
        raise EbiError(f"response has no field {key!r}")
    value = record[key]
    if type(value) not in kinds:
        raise EbiError(f"field {key!r} is {type(value).__name__}")
    return value


def _text(record: Any, key: str) -> str:
    """Return a text or number field as written, with null as ``""``."""
    value = _get(record, key, str, int, float, type(None))
    return "" if value is None else str(value)


def _dicts(record: Any, key: str) -> list[dict[str, Any]]:
    """Return a list-of-objects field, with null as ``[]``."""
    items = _get(record, key, list, type(None)) or []
    if not all(isinstance(item, dict) for item in items):
        raise EbiError(f"field {key!r} is not a list of objects")
    return items


def _expect(found: str, requested: str) -> None:
    if found != requested:
        raise EbiError(f"requested {requested!r} but got a record for {found!r}")


def _check_size(found: int, limit: int) -> None:
    if found > limit:
        raise EbiError(f"response has {found} records, more than limit={limit}")


def go_terms(body: bytes, ids: list[str]) -> list[GoTerm]:
    """Return one term per requested id, in request order.

    QuickGO silently omits unknown ids and answers a secondary (merged) id
    with its primary term; both raise here.

    >>> go_terms(b'{"numberOfHits": 0, "results": []}', ["GO:9999999"])
    Traceback (most recent call last):
    ...
    cz3tools.ebi.trusted.client.EbiError: unknown or merged GO ids: ['GO:9999999']
    """
    records = {_get(r, "id", str): r for r in _dicts(_json(body), "results")}
    missing = [i for i in ids if i not in records]
    if missing:
        raise EbiError(f"unknown or merged GO ids: {missing}")
    return [
        GoTerm(
            go_id=go_id,
            name=_get(records[go_id], "name", str),
            aspect=_get(records[go_id], "aspect", str),
            definition=_text(_get(records[go_id], "definition", dict), "text"),
            is_obsolete=_get(records[go_id], "isObsolete", bool),
        )
        for go_id in ids
    ]


def go_annotations(
    body: bytes, accession: str, aspect: str, limit: int
) -> list[GoAnnotation]:
    """Return one page of annotations, all for ``accession`` and ``aspect``."""
    records = _dicts(_json(body), "results")
    _check_size(len(records), limit)
    rows = []
    for record in records:
        # Isoforms and chains are "UniProtKB:P04637-2" / "UniProtKB:P04637:PRO_1".
        product = _get(record, "geneProductId", str).removeprefix("UniProtKB:")
        _expect(re.split("[-:]", product)[0], accession)
        if aspect != "any":
            _expect(_get(record, "goAspect", str), aspect)
        rows.append(
            GoAnnotation(
                accession=product,
                symbol=_text(record, "symbol"),
                qualifier=_get(record, "qualifier", str),
                go_id=_get(record, "goId", str),
                go_name=_get(record, "goName", str),
                aspect=_get(record, "goAspect", str),
                evidence=_get(record, "goEvidence", str),
                eco_id=_get(record, "evidenceCode", str),
                reference=_text(record, "reference"),
                assigned_by=_get(record, "assignedBy", str),
                taxon_id=_get(record, "taxonId", int),
            )
        )
    return rows


def go_annotation_count(body: bytes) -> int:
    """Return the total number of matching annotations.

    >>> go_annotation_count(b'{"numberOfHits": 155, "results": []}')
    155
    """
    return _count(_json(body), "numberOfHits")


def _count(record: Any, key: str) -> int:
    count: int = _get(record, key, int)
    if count < 0:
        raise EbiError(f"{key} is negative")
    return count


def interpro_entry(body: bytes, accession: str) -> list[InterProEntry]:
    """Return the single InterPro entry in ``body``."""
    entry = _get(_json(body), "metadata", dict)
    _expect(_get(entry, "accession", str), accession)
    names = _get(entry, "name", dict)
    databases = _get(entry, "member_databases", dict, type(None)) or {}
    signatures = [s for db in databases for s in _get(databases, db, dict)]
    go_ids = [_get(term, "identifier", str) for term in _dicts(entry, "go_terms")]
    return [
        InterProEntry(
            accession=accession,
            name=_get(names, "name", str),
            short_name=_text(names, "short"),
            type=_get(entry, "type", str),
            go_ids=",".join(go_ids),
            signatures=",".join(signatures),
        )
    ]


def interpro_matches(body: bytes, accession: str, limit: int) -> list[InterProMatch]:
    """Return every matched region of the protein, one row per fragment.

    Raises, rather than truncating, on more than ``limit`` regions.
    """
    data = _json(body)
    if _get(data, "next", str, type(None)) is not None:
        raise EbiError("InterPro returned only the first page of entries")
    rows = []
    for result in _dicts(data, "results"):
        entry = _get(result, "metadata", dict)
        for protein in _dicts(result, "proteins"):
            _expect(_get(protein, "accession", str).upper(), accession)
            for location in _dicts(protein, "entry_protein_locations"):
                for fragment in _dicts(location, "fragments"):
                    rows.append(
                        InterProMatch(
                            accession=_get(entry, "accession", str),
                            name=_get(entry, "name", str),
                            type=_get(entry, "type", str),
                            start=_get(fragment, "start", int),
                            end=_get(fragment, "end", int),
                        )
                    )
    _check_size(len(rows), limit)
    return rows


def molecule(body: bytes, chembl_id: str) -> list[Molecule]:
    """Return the single ChEMBL molecule in ``body``."""
    record = _json(body)
    _expect(_get(record, "molecule_chembl_id", str), chembl_id)
    properties = _get(record, "molecule_properties", dict, type(None))
    structures = _get(record, "molecule_structures", dict, type(None))
    return [
        Molecule(
            chembl_id=chembl_id,
            name=_text(record, "pref_name"),
            molecule_type=_text(record, "molecule_type"),
            max_phase=_text(record, "max_phase"),
            formula=_text(properties, "full_molformula") if properties else "",
            molecular_weight=_text(properties, "full_mwt") if properties else "",
            smiles=_text(structures, "canonical_smiles") if structures else "",
            inchi_key=_text(structures, "standard_inchi_key") if structures else "",
        )
    ]


def target(body: bytes, chembl_id: str) -> list[Target]:
    """Return the single ChEMBL target in ``body``."""
    record = _json(body)
    _expect(_get(record, "target_chembl_id", str), chembl_id)
    components = _dicts(record, "target_components")
    accessions = [_text(component, "accession") for component in components]
    return [
        Target(
            chembl_id=chembl_id,
            name=_text(record, "pref_name"),
            target_type=_get(record, "target_type", str),
            organism=_text(record, "organism"),
            uniprot_accessions=",".join(a for a in accessions if a),
        )
    ]


def _activity(record: dict[str, Any]) -> Activity:
    return Activity(
        activity_id=_get(record, "activity_id", int),
        molecule_chembl_id=_get(record, "molecule_chembl_id", str),
        target_chembl_id=_text(record, "target_chembl_id"),
        assay_chembl_id=_get(record, "assay_chembl_id", str),
        document_chembl_id=_text(record, "document_chembl_id"),
        assay_type=_text(record, "assay_type"),
        standard_type=_text(record, "standard_type"),
        standard_relation=_text(record, "standard_relation"),
        standard_value=_text(record, "standard_value"),
        standard_units=_text(record, "standard_units"),
        pchembl_value=_text(record, "pchembl_value"),
        data_validity_comment=_text(record, "data_validity_comment"),
    )


def activity(body: bytes, activity_id: int) -> list[Activity]:
    """Return the single ChEMBL activity in ``body``."""
    row = _activity(_json(body))
    _expect(str(row.activity_id), str(activity_id))
    return [row]


def activities(
    body: bytes, by: str, chembl_id: str, standard_type: str, limit: int
) -> list[Activity]:
    """Return one page of activities, all matching the requested filters."""
    records = _dicts(_json(body), "activities")
    _check_size(len(records), limit)
    rows = [_activity(record) for record in records]
    for row in rows:
        found = row.molecule_chembl_id if by == "molecule" else row.target_chembl_id
        _expect(found, chembl_id)
        if standard_type != "any":
            _expect(row.standard_type, standard_type)
    return rows


def activity_count(body: bytes) -> int:
    """Return the total number of matching activities.

    >>> activity_count(b'{"activities": [], "page_meta": {"total_count": 4087}}')
    4087
    """
    return _count(_get(_json(body), "page_meta", dict), "total_count")
