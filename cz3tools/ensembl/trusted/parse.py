"""Validate Ensembl REST arguments and responses; project JSON into rows.

Every function raises :class:`EnsemblError` rather than returning a partial
result. In particular, Ensembl silently clips a sequence region that runs past
the end of a chromosome; here that is an error.
"""

from __future__ import annotations

import json
import re
from typing import Any, TypeVar

import clauz3

from cz3tools.ensembl.trusted.client import EnsemblError

RowT = TypeVar("RowT", bound=clauz3.Row)

PATTERNS = {
    "stable id": re.compile(r"[A-Za-z0-9][A-Za-z0-9_.:-]*"),
    "symbol": re.compile(r"[A-Za-z0-9][A-Za-z0-9_.:()\[\]@*+'-]*"),
    "chromosome": re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]*"),
    "allele": re.compile(r"[ACGTN]+|-"),
    "HGVS": re.compile(r"[A-Za-z0-9][A-Za-z0-9_.()-]*:[cgmnp]\.[A-Za-z0-9_>*=()+?-]+"),
}

# Keys Ensembl omits when it has no value. A ``str`` field on one of these
# reads as ""; any other absent key is an error, so a misspelt field is caught.
OPTIONAL_FEATURE_KEYS = frozenset({
    "canonical_transcript", "description", "display_name", "external_name", "version",
})  # fmt: skip
OPTIONAL_CONSEQUENCE_KEYS = frozenset({
    "amino_acids", "biotype", "cdna_end", "cdna_start", "cds_end", "cds_start",
    "codons", "distance", "flags", "gene_id", "gene_symbol", "gene_symbol_source",
    "hgnc_id", "polyphen_prediction", "polyphen_score", "protein_end",
    "protein_start", "sift_prediction", "sift_score", "transcript_id",
})  # fmt: skip


def check(kind: str, value: str) -> None:
    """Raise unless ``value`` is a well-formed ``kind`` (a ``PATTERNS`` key).

    >>> check("HGVS", "ENST00000269305.9:c.215C>G")
    >>> check("symbol", "l(2)gl")
    >>> check("stable id", "ENSG00000141510/../x")
    Traceback (most recent call last):
    ...
    cz3tools.ensembl.trusted.client.EnsemblError: malformed stable id 'ENSG0000...x'
    """
    if not PATTERNS[kind].fullmatch(value):
        shown = value if len(value) <= 16 else f"{value[:8]}...{value[-1]}"
        raise EnsemblError(f"malformed {kind} {shown!r}")


def _json(body: bytes, endpoint: str, kind: type) -> Any:
    try:
        data = json.loads(body)
    except json.JSONDecodeError as error:
        raise EnsemblError(f"{endpoint} returned invalid JSON") from error
    if isinstance(data, dict) and "error" in data:
        raise EnsemblError(f"{endpoint} error: {data['error']}")
    if not isinstance(data, kind):
        raise EnsemblError(f"{endpoint} did not return a JSON {kind.__name__}")
    return data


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


def _field_value(
    doc: dict[str, Any], name: str, kind: type, optional: frozenset[str]
) -> object:
    value = doc.get(name)
    if value is None:
        if kind is str and name in optional:
            return ""
        raise EnsemblError(f"Ensembl record has no value for field {name!r}")
    if kind is bool:
        if value in (0, 1):
            return bool(value)
    elif kind is int:
        if isinstance(value, int) and not isinstance(value, bool):
            return value
    elif isinstance(value, str | int | float) and not isinstance(value, bool):
        return str(value)
    elif isinstance(value, list) and all(isinstance(v, str) for v in value):
        return ",".join(value)
    raise EnsemblError(
        f"Ensembl field {name!r} is {type(value).__name__}, not {kind.__name__}"
    )


def _rows(
    docs: list[Any], schema: type[RowT], optional: frozenset[str], max_results: int
) -> list[RowT]:
    if len(docs) > max_results:
        raise EnsemblError(
            f"Ensembl returned {len(docs)} records, more than max_results={max_results}"
        )
    fields = schema_fields(schema)
    rows = []
    for doc in docs:
        if not isinstance(doc, dict):
            raise EnsemblError("Ensembl returned a record that is not an object")
        values = {n: _field_value(doc, n, k, optional) for n, k in fields.items()}
        rows.append(schema(**values))
    return rows


def looked_up(body: bytes, species: str, schema: type[RowT]) -> list[RowT]:
    """Project one lookup record, refusing one from another species.

    >>> class Gene(clauz3.Row):
    ...     id: str
    ...     start: int
    >>> body = b'{"id": "ENSG1", "start": 5, "species": "homo_sapiens"}'
    >>> [(g.id, g.start) for g in looked_up(body, "homo_sapiens", Gene)]
    [('ENSG1', 5)]
    >>> looked_up(body, "mus_musculus", Gene)
    Traceback (most recent call last):
    ...
    cz3tools.ensembl.trusted.client.EnsemblError: lookup answered for homo_sapiens
    """
    doc = _json(body, "lookup", dict)
    if doc.get("species") != species:
        raise EnsemblError(f"lookup answered for {doc.get('species')}")
    return _rows([doc], schema, OPTIONAL_FEATURE_KEYS, 1)


def features(body: bytes, schema: type[RowT], max_results: int) -> list[RowT]:
    """Project overlap features, refusing more than ``max_results``."""
    docs = _json(body, "overlap", list)
    return _rows(docs, schema, OPTIONAL_FEATURE_KEYS, max_results)


def _sequence(body: bytes) -> tuple[dict[str, Any], str]:
    doc = _json(body, "sequence", dict)
    seq = doc.get("seq")
    if not isinstance(seq, str) or not seq:
        raise EnsemblError("sequence response has no sequence")
    return doc, seq


def id_sequence(body: bytes, seq_type: str, max_length: int) -> str:
    """Return a stable id's sequence, refusing one over ``max_length``.

    >>> id_sequence(b'{"seq": "MEEP", "molecule": "protein"}', "protein", 4)
    'MEEP'
    """
    doc, seq = _sequence(body)
    expected = "protein" if seq_type == "protein" else "dna"
    if doc.get("molecule") != expected:
        raise EnsemblError(f"sequence is {doc.get('molecule')}, not {expected}")
    if len(seq) > max_length:
        raise EnsemblError(
            f"sequence has length {len(seq)}, more than max_length={max_length}"
        )
    return seq


def region_sequence(body: bytes, start: int, end: int, strand: int) -> str:
    """Return a region's sequence, refusing one Ensembl clipped or moved.

    >>> region_sequence(b'{"id": "chromosome:GRCh38:17:5:8:1", "seq": "ACGT"}', 5, 8, 1)
    'ACGT'
    """
    doc, seq = _sequence(body)
    if not str(doc.get("id")).endswith(f":{start}:{end}:{strand}"):
        raise EnsemblError(f"Ensembl answered for {doc.get('id')}, not the full region")
    if len(seq) != end - start + 1:
        raise EnsemblError(f"region sequence has length {len(seq)}")
    return seq


def consequences(body: bytes, schema: type[RowT], max_results: int) -> list[RowT]:
    """Project one variant's VEP answer, one row per transcript consequence.

    Fields of the variant itself (``most_severe_consequence``, ``start``...)
    are repeated on every row; an intergenic variant yields intergenic rows.

    >>> class Hit(clauz3.Row):
    ...     gene_symbol: str
    ...     consequence_terms: str
    ...     most_severe_consequence: str
    >>> body = (b'[{"most_severe_consequence": "intron_variant",'
    ...         b' "transcript_consequences": [{"gene_symbol": "TP53",'
    ...         b' "consequence_terms": ["intron_variant", "non_coding"]}]}]')
    >>> [hit.consequence_terms for hit in consequences(body, Hit, 5)]
    ['intron_variant,non_coding']
    """
    variants = _json(body, "vep", list)
    if len(variants) != 1 or not isinstance(variants[0], dict):
        raise EnsemblError("vep must answer for exactly one variant")
    [variant] = variants
    found = [
        *variant.get("transcript_consequences", []),
        *variant.get("intergenic_consequences", []),
    ]
    if not found:
        raise EnsemblError("vep returned no transcript or intergenic consequences")
    docs = [{**variant, **consequence} for consequence in found]
    return _rows(docs, schema, OPTIONAL_CONSEQUENCE_KEYS, max_results)
