"""Build UniProt queries from typed values and validate responses.

Every function raises :class:`UniProtError` rather than returning a partial
result or one UniProt did not compute for the request as given.
"""

from __future__ import annotations

import json
import re
from collections.abc import Callable
from typing import Any, TypeVar

import clauz3

from cz3tools.uniprot.trusted.client import Response, UniProtError

RowT = TypeVar("RowT", bound=clauz3.Row)

# https://www.uniprot.org/help/accession_numbers, plus an isoform suffix.
ACCESSION_PATTERN = re.compile(
    r"([OPQ][0-9][A-Z0-9]{3}[0-9]|[A-NR-Z][0-9]([A-Z][A-Z0-9]{2}[0-9]){1,2})"
    r"(-[0-9]+)?"
)
MAPPING_ID_PATTERN = re.compile(r"[A-Za-z0-9_.:/()@-]{1,100}")
JOB_ID_PATTERN = re.compile(r"[A-Za-z0-9]+")
VALUE_PATTERNS = {
    "ec": re.compile(r"[0-9]+(\.([0-9]+|n[0-9]+|-)){3}"),
    "go": re.compile(r"[0-9]{7}"),
}


class IdMapping(clauz3.Row):
    """One mapping of ``source_id``; ``mapped`` is false when there is none."""

    source_id: str
    target_id: str
    mapped: bool


def search_query(field: str, value: str, organism_id: int, reviewed: str) -> str:
    """Build a UniProtKB query from typed parts; ``value`` is always one phrase.

    >>> search_query("gene_exact", "TP53", 9606, "reviewed")
    'gene_exact:"TP53" AND organism_id:9606 AND reviewed:true'
    >>> search_query("go", "GO:0005634", 0, "any")
    'go:"0005634"'
    >>> search_query("gene", 'TP53" OR gene:"BRCA1', 0, "any")
    Traceback (most recent call last):
    ...
    cz3tools.uniprot.trusted.client.UniProtError: value may not contain " \\ or *
    """
    if field == "go":
        value = value.removeprefix("GO:")
    if any(char in value for char in '"\\*'):
        raise UniProtError('value may not contain " \\ or *')
    if not value.isprintable() or not any(char.isalnum() for char in value):
        raise UniProtError(f"value {value!r} is not searchable text")
    if field in VALUE_PATTERNS and not VALUE_PATTERNS[field].fullmatch(value):
        raise UniProtError(f"malformed {field} value {value!r}")
    parts = [f'{field}:"{value}"']
    if organism_id:
        parts.append(f"organism_id:{organism_id}")
    if reviewed != "any":
        parts.append(f"reviewed:{'true' if reviewed == 'reviewed' else 'false'}")
    return " AND ".join(parts)


def check_accession(accession: str) -> None:
    """Raise unless ``accession`` is a UniProtKB accession or isoform id.

    >>> check_accession("P04637"), check_accession("P04637-2")
    (None, None)
    >>> check_accession("P53_HUMAN")
    Traceback (most recent call last):
    ...
    cz3tools.uniprot.trusted.client.UniProtError: malformed accession 'P53_HUMAN'
    """
    if not ACCESSION_PATTERN.fullmatch(accession):
        raise UniProtError(f"malformed accession {accession!r}")


def check_mapping_ids(ids: list[str]) -> None:
    """Raise unless every id is a plain token and none repeats."""
    for value in ids:
        if not MAPPING_ID_PATTERN.fullmatch(value):
            raise UniProtError(f"malformed id {value!r}")
    if len(set(ids)) != len(ids):
        raise UniProtError("duplicate ids in request")


def _object(response: Response, what: str) -> dict[str, Any]:
    data = json.loads(response.body)
    if not isinstance(data, dict):
        raise UniProtError(f"{what} returned a non-object JSON value")
    if "messages" in data or "errors" in data:
        raise UniProtError(f"{what}: {data.get('messages') or data.get('errors')}")
    return data


def _results(response: Response, what: str) -> tuple[dict[str, Any], list[Any]]:
    data = _object(response, what)
    results = data.get("results")
    if not isinstance(results, list):
        raise UniProtError(f"{what} response has no results list")
    return data, results


def total_results(response: Response) -> int:
    """Return the hit count UniProt reports in ``X-Total-Results``.

    >>> total_results(Response(200, {"x-total-results": "580"}, b'{"results": []}'))
    580
    """
    _object(response, "search")
    total = response.headers.get("x-total-results", "")
    if not total.isdigit():
        raise UniProtError("search response has no X-Total-Results count")
    return int(total)


def _protein_name(entry: dict[str, Any]) -> object:
    names = entry["proteinDescription"]
    best = names.get("recommendedName") or (names.get("submissionNames") or [None])[0]
    return best["fullName"]["value"] if best else ""


def _gene_name(entry: dict[str, Any]) -> object:
    for gene in entry.get("genes") or []:
        if "geneName" in gene:
            return gene["geneName"]["value"]
    return ""


def _function(entry: dict[str, Any]) -> object:
    texts = [
        text["value"]
        for comment in entry.get("comments") or []
        if comment.get("commentType") == "FUNCTION"
        for text in comment["texts"]
    ]
    return "\n".join(texts)


# Row field -> (type, UniProt ``fields`` name, reader of the entry JSON).
ENTRY_FIELDS: dict[str, tuple[type, str, Callable[[dict[str, Any]], object]]] = {
    "accession": (str, "accession", lambda e: e["primaryAccession"]),
    "entry_name": (str, "id", lambda e: e["uniProtkbId"]),
    "reviewed": (bool, "reviewed", lambda e: "Swiss-Prot" in e["entryType"]),
    "protein_name": (str, "protein_name", _protein_name),
    "gene_name": (str, "gene_names", _gene_name),
    "organism_name": (
        str,
        "organism_name",
        lambda e: e["organism"]["scientificName"],
    ),
    "organism_id": (int, "organism_id", lambda e: e["organism"]["taxonId"]),
    "length": (int, "length", lambda e: e["sequence"]["length"]),
    "function": (str, "cc_function", _function),
    "sequence": (str, "sequence", lambda e: e["sequence"]["value"]),
}


def schema_fields(schema: type[clauz3.Row]) -> list[str]:
    """Return a Row schema's field names, refusing unknown names and types.

    >>> class Protein(clauz3.Row):
    ...     accession: str
    ...     length: int
    >>> schema_fields(Protein)
    ['accession', 'length']
    """
    if not isinstance(schema, type) or not issubclass(schema, clauz3.Row):
        raise TypeError("schema must be a clauz3.Row subclass")
    names = list(schema.__annotations__)
    if not names:
        raise TypeError(f"{schema.__name__} declares no fields")
    for name in names:
        if name not in ENTRY_FIELDS:
            raise TypeError(f"{schema.__name__}.{name} is not one of {[*ENTRY_FIELDS]}")
        kind = ENTRY_FIELDS[name][0]
        if schema.__annotations__[name] is not kind:
            raise TypeError(f"{schema.__name__}.{name} must be {kind.__name__}")
    return names


def fields_param(schema: type[clauz3.Row]) -> str:
    """Return the ``fields`` parameter; the identity fields are always requested."""
    names = ["accession", "reviewed", "organism_id", *schema_fields(schema)]
    return ",".join(dict.fromkeys(ENTRY_FIELDS[name][1] for name in names))


def _read(entry: dict[str, Any], name: str) -> Any:
    kind, _, read = ENTRY_FIELDS[name]
    value = read(entry)
    if type(value) is not kind:
        raise UniProtError(
            f"entry field {name!r} is {type(value).__name__}, not {kind.__name__}"
        )
    return value


def _row(entry: dict[str, Any], schema: type[RowT]) -> RowT:
    if entry["entryType"] == "Inactive":
        raise UniProtError(
            f"entry {entry['primaryAccession']} is inactive:"
            f" {entry.get('inactiveReason')}"
        )
    return schema(**{name: _read(entry, name) for name in schema_fields(schema)})


def search_rows(
    response: Response,
    schema: type[RowT],
    organism_id: int,
    reviewed: str,
    size: int,
) -> list[RowT]:
    """Project a search page onto ``schema``, checking the filters were applied."""
    _, entries = _results(response, "search")
    if len(entries) > size:
        raise UniProtError(f"search returned {len(entries)} entries for size={size}")
    for entry in entries:
        if organism_id and _read(entry, "organism_id") != organism_id:
            raise UniProtError("search returned an entry from another organism")
        if reviewed != "any" and _read(entry, "reviewed") != (reviewed == "reviewed"):
            raise UniProtError(f"search returned an entry that is not {reviewed}")
    return [_row(entry, schema) for entry in entries]


def entry_row(response: Response, accession: str, schema: type[RowT]) -> RowT:
    """Project one entry onto ``schema``; it must be the entry asked for."""
    entry = _object(response, f"entry {accession}")
    row = _row(entry, schema)
    if entry["primaryAccession"] != accession:
        raise UniProtError(
            f"asked for {accession}, UniProt returned {entry['primaryAccession']}"
        )
    return row


def job_id(response: Response) -> str:
    """Return the job id from an ``idmapping/run`` response.

    >>> job_id(Response(200, {}, b'{"jobId": "zKw9tFu2F0"}'))
    'zKw9tFu2F0'
    """
    value = _object(response, "idmapping run").get("jobId")
    if not isinstance(value, str) or not JOB_ID_PATTERN.fullmatch(value):
        raise UniProtError("idmapping run returned no usable job id")
    return value


def job_finished(response: Response) -> bool:
    """Return whether a job is done; raise if it failed.

    >>> job_finished(Response(200, {}, b'{"jobStatus": "RUNNING"}'))
    False
    >>> job_finished(Response(303, {}, b'{"jobStatus": "FINISHED"}'))
    True
    """
    status = _object(response, "idmapping status").get("jobStatus")
    if status not in ("NEW", "RUNNING", "FINISHED"):
        raise UniProtError(f"idmapping job status is {status!r}")
    return bool(status == "FINISHED")


def mappings(response: Response, ids: list[str], max_results: int) -> list[IdMapping]:
    """Return every mapping, then one ``mapped=False`` row per unmapped id.

    More than ``max_results`` rows is an error rather than a silent truncation,
    and so is an id that UniProt reports neither as mapped nor as failed.

    >>> body = b'{"results": [{"from": "P04637", "to": "7157"}], "failedIds": ["X"]}'
    >>> page = Response(200, {"x-total-results": "1"}, body)
    >>> rows = mappings(page, ["P04637", "X"], 5)
    >>> [(row.source_id, row.target_id, row.mapped) for row in rows]
    [('P04637', '7157', True), ('X', '', False)]
    """
    data, results = _results(response, "idmapping results")
    failed = data.get("failedIds") or []
    total = total_results(response) + len(failed)
    if total > max_results:
        raise UniProtError(f"idmapping has {total} rows, more than {max_results}")
    if total != len(results) + len(failed):
        raise UniProtError("idmapping results are incomplete")
    rows = [
        IdMapping(source_id=r["from"], target_id=r["to"], mapped=True) for r in results
    ]
    rows += [IdMapping(source_id=i, target_id="", mapped=False) for i in failed]
    if not all(isinstance(row.target_id, str) for row in rows):
        raise UniProtError("idmapping returned a target that is not an id")
    if {row.source_id for row in rows} != set(ids):
        raise UniProtError("idmapping did not account for exactly the requested ids")
    return rows
