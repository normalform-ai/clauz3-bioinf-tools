"""Validate E-utilities responses and project them into typed values.

Every function raises :class:`NcbiError` rather than returning a partial or
empty result for a request NCBI did not answer as asked. In particular, esearch
silently drops search terms it cannot match and answers the remaining query
(observed across all Entrez databases; see ToolUniverse
``ncbi_eutils_tool.esearch_query_disclosure``), so a broadened query is an
error here, not a result.
"""

from __future__ import annotations

import json
import re
from typing import Any, TypeVar

import clauz3

from cz3tools.ncbi.trusted.client import NcbiError

RowT = TypeVar("RowT", bound=clauz3.Row)

UID_PATTERN = re.compile(r"^[0-9]+$")
ACCESSION_PATTERN = re.compile(r"^[A-Za-z0-9_.]+$")


def check_ids(ids: list[str], pattern: re.Pattern[str] = UID_PATTERN) -> None:
    """Raise unless every id matches ``pattern`` and none repeats.

    >>> check_ids(["7157", "672"])
    >>> check_ids(["NM_000546.6"], ACCESSION_PATTERN)
    >>> check_ids(["7157&db=pubmed"])
    Traceback (most recent call last):
    ...
    cz3tools.ncbi.trusted.client.NcbiError: malformed id '7157&db=pubmed'
    """
    for value in ids:
        if not pattern.match(value):
            raise NcbiError(f"malformed id {value!r}")
    if len(set(ids)) != len(ids):
        raise NcbiError("duplicate ids in request")


def _json(body: bytes, endpoint: str) -> dict[str, Any]:
    try:
        data = json.loads(body)
    except json.JSONDecodeError as error:
        raise NcbiError(f"{endpoint} returned invalid JSON") from error
    if not isinstance(data, dict):
        raise NcbiError(f"{endpoint} returned a non-object JSON value")
    if "error" in data or "ERROR" in data:
        raise NcbiError(f"{endpoint} error: {data.get('error') or data.get('ERROR')}")
    return data


def _as_list(value: Any) -> list[Any]:
    if isinstance(value, list):
        return [v for v in value if v]
    if isinstance(value, str) and value.strip():
        return [value]
    return []


def _search_result(body: bytes) -> dict[str, Any]:
    result = _json(body, "esearch").get("esearchresult")
    if not isinstance(result, dict):
        raise NcbiError("esearch response has no esearchresult")
    if "ERROR" in result:
        raise NcbiError(f"esearch error: {result['ERROR']}")
    errors = result.get("errorlist") or {}
    warnings = result.get("warninglist") or {}
    altered = {
        "terms not found": _as_list(errors.get("phrasesnotfound")),
        "fields not found": _as_list(errors.get("fieldsnotfound")),
        "quoted phrases not found": _as_list(warnings.get("quotedphrasesnotfound")),
        "phrases ignored": _as_list(warnings.get("phrasesignored")),
    }
    problems = "; ".join(f"{k}: {v}" for k, v in altered.items() if v)
    if problems:
        raise NcbiError(f"NCBI did not run the query as submitted ({problems})")
    return result


def search_ids(body: bytes, retmax: int) -> list[str]:
    """Return the UIDs from an esearch JSON response.

    >>> search_ids(b'{"esearchresult": {"count": "2", "idlist": ["7157", "672"]}}', 5)
    ['7157', '672']
    >>> search_ids(b'{"esearchresult": {"idlist": ["1"],'  # doctest: +ELLIPSIS
    ...            b' "errorlist": {"phrasesnotfound": ["zzqx"]}}}', 5)
    Traceback (most recent call last):
    ...
    cz3tools.ncbi.trusted.client.NcbiError: NCBI did not run the query ... ['zzqx'])
    """
    ids = _search_result(body).get("idlist")
    if not isinstance(ids, list) or not all(isinstance(i, str) for i in ids):
        raise NcbiError("esearch idlist is not a list of strings")
    if len(ids) > retmax:
        raise NcbiError(f"esearch returned {len(ids)} ids for retmax={retmax}")
    check_ids(ids)
    return ids


def search_count(body: bytes) -> int:
    """Return the total hit count from an esearch JSON response.

    >>> search_count(b'{"esearchresult": {"count": "12703", "idlist": []}}')
    12703
    """
    count = _search_result(body).get("count")
    if not isinstance(count, str) or not count.isdigit():
        raise NcbiError("esearch count is not a non-negative integer")
    return int(count)


def _field_value(doc: dict[str, Any], name: str, kind: type, uid: str) -> object:
    if name not in doc:
        raise NcbiError(f"esummary record {uid} has no field {name!r}")
    value = doc[name]
    if kind is bool:
        if isinstance(value, bool):
            return value
    elif kind is int:
        if isinstance(value, int) and not isinstance(value, bool):
            return value
        if isinstance(value, str) and re.fullmatch(r"-?[0-9]+", value):
            return int(value)
    elif kind is str:
        if isinstance(value, str):
            return value
        if isinstance(value, int) and not isinstance(value, bool):
            return str(value)
    raise NcbiError(
        f"esummary record {uid} field {name!r} is {type(value).__name__},"
        f" not {kind.__name__}"
    )


def schema_fields(schema: type[clauz3.Row]) -> dict[str, type]:
    """Return a Row schema's ``{field: type}``, refusing unsupported types."""
    if not isinstance(schema, type) or not issubclass(schema, clauz3.Row):
        raise TypeError("schema must be a clauz3.Row subclass")
    fields = dict(schema.__annotations__)
    if not fields:
        raise TypeError(f"{schema.__name__} declares no fields")
    for name, kind in fields.items():
        if kind not in (str, int, bool):
            raise TypeError(f"{schema.__name__}.{name} must be str, int or bool")
    return fields


def summaries(body: bytes, ids: list[str], schema: type[RowT]) -> list[RowT]:
    """Project an esummary JSON response onto ``schema``, one row per id.

    Field names are esummary document keys (for example ``uid``, ``name`` and
    ``description`` for ``db=gene``). Rows come back in request order.

    >>> class Gene(clauz3.Row):
    ...     uid: str
    ...     name: str
    >>> body = b'{"result": {"7157": {"uid": "7157", "name": "TP53"}}}'
    >>> [(g.uid, g.name) for g in summaries(body, ["7157"], Gene)]
    [('7157', 'TP53')]
    """
    fields = schema_fields(schema)
    result = _json(body, "esummary").get("result")
    if not isinstance(result, dict):
        raise NcbiError("esummary response has no result")
    rows = []
    for uid in ids:
        doc = result.get(uid)
        if not isinstance(doc, dict):
            raise NcbiError(f"esummary returned no record for id {uid}")
        if "error" in doc:
            raise NcbiError(f"esummary id {uid}: {doc['error']}")
        values = {n: _field_value(doc, n, k, uid) for n, k in fields.items()}
        rows.append(schema(**values))
    return rows


def fetched_text(body: bytes) -> str:
    """Return an efetch body as text, refusing empty or error responses.

    >>> fetched_text(b">NM_000546.6 TP53\\nACGT\\n")[:12]
    '>NM_000546.6'
    >>> fetched_text(b"<eFetchResult><ERROR>bad id</ERROR></eFetchResult>")
    Traceback (most recent call last):
    ...
    cz3tools.ncbi.trusted.client.NcbiError: efetch reported an error
    """
    text = body.decode("utf-8", errors="replace")
    if not text.strip():
        raise NcbiError("efetch returned an empty response")
    head = text.lstrip()[:200]
    if "<ERROR>" in text or head.startswith("Error") or '"error"' in head:
        raise NcbiError("efetch reported an error")
    return text


def linked_ids(body: bytes, db: str, linkname: str, retmax: int) -> list[str]:
    """Return the ``db`` UIDs linked under ``linkname`` from an elink response.

    A link set under ``linkname`` that targets another database is an error.
    An id with no links under ``linkname`` yields ``[]``. More than ``retmax``
    links is an error rather than a silent truncation.

    >>> body = (b'{"linksets": [{"linksetdbs": [{"dbto": "pubmed",'
    ...         b' "linkname": "gene_pubmed", "links": ["1", "2"]}]}]}')
    >>> linked_ids(body, "pubmed", "gene_pubmed", 10)
    ['1', '2']
    >>> linked_ids(body, "pubmed", "gene_pubmed", 1)  # doctest: +ELLIPSIS
    Traceback (most recent call last):
    ...
    cz3tools.ncbi.trusted.client.NcbiError: elink found 2 ... more than retmax=1
    """
    linksets = _json(body, "elink").get("linksets")
    if not isinstance(linksets, list) or len(linksets) != 1:
        raise NcbiError("elink response must contain exactly one linkset")
    linkset = linksets[0]
    if not isinstance(linkset, dict) or "ERROR" in linkset:
        raise NcbiError(f"elink error: {linkset}")
    links: list[str] = []
    for entry in linkset.get("linksetdbs") or []:
        if isinstance(entry, dict) and entry.get("linkname") == linkname:
            if entry.get("dbto") != db:
                raise NcbiError(
                    f"elink {linkname} targets {entry.get('dbto')}, not {db}"
                )
            links = [str(link) for link in entry.get("links") or []]
    if len(links) > retmax:
        raise NcbiError(
            f"elink found {len(links)} {linkname} links, more than retmax={retmax}"
        )
    check_ids(links)
    return links
