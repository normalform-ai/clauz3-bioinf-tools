"""Trusted effects over RCSB PDB and AlphaFold DB: search, describe, download.

Each effect makes one read-only request to a fixed host (``search.rcsb.org``,
``data.rcsb.org`` or ``alphafold.ebi.ac.uk``) built from typed arguments; no
effect accepts a URL or an RCSB query. Each performs one ``RcsbQuery`` or
``AlphaFoldQuery`` event; ``pdb_search_sequence`` also performs
``SequenceEgress``, because it sends the user's sequence. Only
``alphafold_download`` touches the disk: it performs the stdlib filesystem
``Write`` event on its ``path``. Bodies run only under ``clauz3 run``.

Ids and model versions are checked at runtime, not by preconditions, so values
returned by one effect can be passed to another without a guard.

Agents should pass every argument explicitly.
"""

from __future__ import annotations

from pathlib import Path

import clauz3
import deal
from clauz3._path_safety import is_plain_path
from clauz3.events import performs
from cz3tools.filesystem.trusted.events import Write

from cz3tools.pdb_alphafold.trusted import parse
from cz3tools.pdb_alphafold.trusted.client import StructureError, default_client
from cz3tools.pdb_alphafold.trusted.events import (
    AlphaFoldQuery,
    RcsbQuery,
    SequenceEgress,
)
from cz3tools.pdb_alphafold.trusted.parse import (
    AlphaFoldModel,
    PdbEntry,
    PolymerEntity,
)


@clauz3.requires(
    lambda text: 0 < len(text) and len(text) <= 500,
    message="text must be 1-500 characters",
)
@clauz3.requires(
    lambda text: (
        '"' not in text
        and "|" not in text
        and "*" not in text
        and "+" not in text
        and " -" not in text
        and not text.startswith("-")
    ),
    message='text must be plain words, without the search operators " | * + -',
)
@clauz3.ensures(lambda result: result >= 0)
@deal.has("network", "io", "global", "import")
@clauz3.trusted
@performs(lambda text: RcsbQuery(text))
def pdb_search_count(text: str) -> int:
    """Return how many experimental PDB entries match every word of ``text``."""
    request = parse.search_request(parse.text_query(text), "entry", 1)
    return parse.search_count(default_client().search(request))


@clauz3.requires(
    lambda text, max_results: 0 < len(text) and len(text) <= 500,
    message="text must be 1-500 characters",
)
@clauz3.requires(
    lambda text, max_results: (
        '"' not in text
        and "|" not in text
        and "*" not in text
        and "+" not in text
        and " -" not in text
        and not text.startswith("-")
    ),
    message='text must be plain words, without the search operators " | * + -',
)
@clauz3.requires(
    lambda text, max_results: 1 <= max_results and max_results <= 100,
    message="max_results must be between 1 and 100",
)
@clauz3.ensures(lambda text, max_results, result: len(result) <= max_results)
@deal.has("network", "io", "global", "import")
@clauz3.trusted
@performs(lambda text: RcsbQuery(text))
def pdb_search_text(text: str, max_results: int) -> list[str]:
    """Return ids of the best ``max_results`` PDB entries matching ``text``.

    Entries must match every word. This is the first page by RCSB relevance,
    not necessarily every match; ``pdb_search_count`` gives the total. ``text``
    is sent to RCSB verbatim, so it is a data channel to an external service.
    """
    request = parse.search_request(parse.text_query(text), "entry", max_results)
    body = default_client().search(request)
    return parse.search_ids(body, parse.PDB_ID, max_results)


@clauz3.requires(
    lambda accession, max_results: 1 <= max_results and max_results <= 100,
    message="max_results must be between 1 and 100",
)
@clauz3.ensures(lambda accession, max_results, result: len(result) <= max_results)
@deal.has("network", "io", "global", "import")
@clauz3.trusted
@performs(lambda accession: RcsbQuery(accession))
def pdb_search_uniprot(accession: str, max_results: int) -> list[str]:
    """Return ids of up to ``max_results`` PDB entries containing a protein.

    ``accession`` is a UniProt accession such as ``P04637``, without an isoform
    suffix. Well-studied proteins have hundreds of entries; this is one page.
    """
    query = parse.uniprot_query(accession)
    body = default_client().search(parse.search_request(query, "entry", max_results))
    return parse.search_ids(body, parse.PDB_ID, max_results)


@clauz3.requires(
    lambda sequence, min_identity_percent, max_results: (
        10 <= len(sequence) and len(sequence) <= 5000
    ),
    message="sequence must be 10-5000 residues",
)
@clauz3.requires(
    lambda sequence, min_identity_percent, max_results: (
        1 <= min_identity_percent and min_identity_percent <= 100
    ),
    message="min_identity_percent must be between 1 and 100",
)
@clauz3.requires(
    lambda sequence, min_identity_percent, max_results: (
        1 <= max_results and max_results <= 100
    ),
    message="max_results must be between 1 and 100",
)
@clauz3.ensures(
    lambda sequence, min_identity_percent, max_results, result: (
        len(result) <= max_results
    )
)
@deal.has("network", "io", "global", "import")
@clauz3.trusted
@performs(lambda sequence: [RcsbQuery(sequence), SequenceEgress()])
def pdb_search_sequence(
    sequence: str, min_identity_percent: int, max_results: int
) -> list[str]:
    """Return polymer entity ids (``4HHB_1``) similar to a protein sequence.

    Best ``max_results`` hits with E-value <= 0.1. ``sequence`` is upper-case
    one-letter code and is sent to RCSB, so do not pass unpublished sequences
    without the user's agreement.
    """
    query = parse.sequence_query(sequence, min_identity_percent)
    request = parse.search_request(query, "polymer_entity", max_results)
    body = default_client().search(request)
    return parse.search_ids(body, parse.ENTITY_ID, max_results)


@clauz3.ensures(lambda result: len(result) == 1)
@deal.has("network", "io", "global", "import")
@clauz3.trusted
@performs(lambda pdb_id: RcsbQuery(pdb_id))
def pdb_entry(pdb_id: str) -> list[PdbEntry]:
    """Return title, method, resolution and release date of one PDB entry.

    The list always has exactly one row. Raises if ``pdb_id`` (four
    characters) is malformed or unknown.
    """
    parse.check_id(pdb_id, parse.PDB_ID, "PDB id")
    return [parse.pdb_entry(default_client().core(f"entry/{pdb_id}"), pdb_id)]


@clauz3.ensures(lambda result: len(result) == 1)
@deal.has("network", "io", "global", "import")
@clauz3.trusted
@performs(lambda entity_id: RcsbQuery(entity_id))
def pdb_polymer_entity(entity_id: str) -> list[PolymerEntity]:
    """Return sequence, chains, organism and UniProt ids of one PDB polymer.

    ``entity_id`` is ``<pdb id>_<entity number>``, e.g. ``4HHB_1``. The list
    always has exactly one row. Raises if the entity is malformed or unknown.
    """
    parse.check_id(entity_id, parse.ENTITY_ID, "polymer entity id")
    path = "polymer_entity/" + entity_id.replace("_", "/")
    return [parse.polymer_entity(default_client().core(path), entity_id)]


@clauz3.requires(
    lambda accession, max_models: 1 <= max_models and max_models <= 100,
    message="max_models must be between 1 and 100",
)
@clauz3.ensures(lambda accession, max_models, result: len(result) <= max_models)
@deal.has("network", "io", "global", "import")
@clauz3.trusted
@performs(lambda accession: AlphaFoldQuery(accession))
def alphafold_models(accession: str, max_models: int) -> list[AlphaFoldModel]:
    """Return AlphaFold DB models of a UniProt accession, with mean pLDDT.

    An accession's isoforms are separate models (TP53 has nine). Raises if
    there are more than ``max_models``, rather than truncating, and if
    AlphaFold DB has no model for ``accession``.
    """
    parse.check_id(accession, parse.ISOFORM, "UniProt accession")
    return parse.alphafold_models(default_client().prediction(accession), max_models)


@clauz3.requires(
    lambda model_id, version, file_type, path: (
        file_type in ["cif", "bcif", "pdb", "plddt", "pae"]
    ),
    message="file_type must be cif, bcif, pdb, plddt or pae",
)
@clauz3.requires(
    lambda model_id, version, file_type, path: len(path) > 0 and is_plain_path(path),
    message="path must be non-empty with no .., . or empty segments, or backslashes",
)
@clauz3.ensures(lambda result: 0 < result and result <= 100000000)
@deal.has("network", "io", "global", "import", "write")
@clauz3.trusted
@performs(lambda model_id, path: [AlphaFoldQuery(model_id), Write(path)])
def alphafold_download(model_id: str, version: int, file_type: str, path: str) -> int:
    """Save one AlphaFold DB file to ``path`` and return its size in bytes.

    Take ``model_id`` (``AF-P04637-F1``) and ``version`` from
    ``alphafold_models``. ``file_type`` is a structure (``cif``, ``bcif``,
    ``pdb``) or JSON confidence data (``plddt`` per residue, ``pae`` predicted
    aligned error). Creates missing parent directories and replaces an existing
    file. Nothing is written if the file is missing, incomplete or over 100 MB.
    """
    name = parse.model_file_name(model_id, version, file_type)
    content = default_client().model_file(name)
    if not content:
        raise StructureError(f"AlphaFold DB file {name} is empty")
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    return Path(path).write_bytes(content)
