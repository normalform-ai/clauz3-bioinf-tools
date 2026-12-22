"""Trusted EBI effects: QuickGO, InterPro and ChEMBL lookups.

Each effect is a read-only GET against ``www.ebi.ac.uk`` at one fixed path
template, built from typed arguments; no effect accepts a URL or query text.
The prover records each call as a fact and performs one event naming the
service and resource read. Bodies run only under ``clauz3 run``.

Preconditions repeat allowlists as literals because precondition lambdas cannot
reference module constants; the tests check that they agree with ``ASPECTS``
and ``STANDARD_TYPES``. Identifier syntax is checked by the bodies, before any
request is sent.

Every record effect returns a list, because Clauz3 models returned rows only
inside lists; single-record lookups return exactly one row or raise.
"""

from __future__ import annotations

import clauz3
import deal
from clauz3.events import performs

from cz3tools.ebi.trusted import parse
from cz3tools.ebi.trusted.client import default_client
from cz3tools.ebi.trusted.events import (
    ChemblActivityQuery,
    ChemblMoleculeQuery,
    ChemblTargetQuery,
    InterProEntryQuery,
    InterProProteinQuery,
    QuickGoAnnotationQuery,
    QuickGoTermQuery,
)
from cz3tools.ebi.trusted.rows import (
    Activity,
    GoAnnotation,
    GoTerm,
    InterProEntry,
    InterProMatch,
    Molecule,
    Target,
)

ASPECTS = ("any", "biological_process", "cellular_component", "molecular_function")
STANDARD_TYPES = (
    "any", "AC50", "CC50", "EC50", "ED50", "GI50", "IC50", "Kd", "Ki", "MIC",
    "Potency",
)  # fmt: skip


@clauz3.requires(
    lambda ids: 0 < len(ids) and len(ids) <= 25,
    message="ids must contain 1-25 GO ids",
)
@clauz3.ensures(lambda ids, result: len(result) == len(ids))
@deal.has("network", "io", "global", "import")
@clauz3.trusted
@performs(lambda: QuickGoTermQuery())
def quickgo_terms(ids: list[str]) -> list[GoTerm]:
    """Return one GO term per id (``GO:0006915``), in request order.

    Raises if any id is malformed, duplicated, unknown, or merged into another
    term. Obsolete terms are returned with ``is_obsolete`` set.
    """
    parse.check_go_ids(ids)
    return parse.go_terms(default_client().get("quickgo/term", ",".join(ids), {}), ids)


def _annotation_params(accession: str, aspect: str, limit: int) -> dict[str, str]:
    parse.check_id(accession, parse.UNIPROT_ACCESSION)
    params = {
        "geneProductId": accession,
        "includeFields": "goName",
        "limit": str(limit),
        "page": "1",
    }
    if aspect != "any":
        params["aspect"] = aspect
    return params


@clauz3.requires(
    lambda accession, aspect, limit: aspect in [
        "any", "biological_process", "cellular_component", "molecular_function",
    ],
    message="aspect must be a GO aspect or 'any'",
)  # fmt: skip
@clauz3.requires(
    lambda accession, aspect, limit: 1 <= limit and limit <= 200,
    message="limit must be between 1 and 200",
)
@clauz3.ensures(lambda accession, aspect, limit, result: len(result) <= limit)
@deal.has("network", "io", "global", "import")
@clauz3.trusted
@performs(lambda: QuickGoAnnotationQuery())
def quickgo_annotations(accession: str, aspect: str, limit: int) -> list[GoAnnotation]:
    """Return the first ``limit`` GO annotations of a UniProt accession.

    This is a page, not necessarily every annotation; use
    ``quickgo_annotation_count`` first to learn the total. Negated annotations
    are included: check ``qualifier`` for a ``NOT|`` prefix. An accession with
    no annotations, or unknown to QuickGO, yields ``[]``.
    """
    params = _annotation_params(accession, aspect, limit)
    body = default_client().get("quickgo/annotation", "", params)
    return parse.go_annotations(body, accession, aspect, limit)


@clauz3.requires(
    lambda accession, aspect: aspect in [
        "any", "biological_process", "cellular_component", "molecular_function",
    ],
    message="aspect must be a GO aspect or 'any'",
)  # fmt: skip
@clauz3.ensures(lambda result: result >= 0)
@deal.has("network", "io", "global", "import")
@clauz3.trusted
@performs(lambda: QuickGoAnnotationQuery())
def quickgo_annotation_count(accession: str, aspect: str) -> int:
    """Return how many GO annotations a UniProt accession has."""
    params = _annotation_params(accession, aspect, 1)
    return parse.go_annotation_count(
        default_client().get("quickgo/annotation", "", params)
    )


@clauz3.ensures(lambda result: len(result) == 1)
@deal.has("network", "io", "global", "import")
@clauz3.trusted
@performs(lambda: InterProEntryQuery())
def interpro_entry(accession: str) -> list[InterProEntry]:
    """Return the InterPro entry ``accession`` (``IPR011615``) as one row.

    Raises if the entry does not exist. Member-database signatures such as
    ``PF00870`` are listed in the row but are not accepted as ``accession``.
    """
    parse.check_id(accession, parse.INTERPRO_ID)
    body = default_client().get("interpro/entry", accession, {})
    return parse.interpro_entry(body, accession)


@clauz3.requires(
    lambda accession, limit: 1 <= limit and limit <= 500,
    message="limit must be between 1 and 500",
)
@clauz3.ensures(lambda accession, limit, result: len(result) <= limit)
@deal.has("network", "io", "global", "import")
@clauz3.trusted
@performs(lambda: InterProProteinQuery())
def interpro_protein_matches(accession: str, limit: int) -> list[InterProMatch]:
    """Return every InterPro match on a UniProt accession, one row per region.

    Covers all entry types (families and superfamilies as well as domains);
    filter on ``type``. Raises if there are more than ``limit`` regions rather
    than truncating, and if InterPro has no data for the accession, which it
    does not distinguish from an unknown accession.
    """
    parse.check_id(accession, parse.UNIPROT_ACCESSION)
    body = default_client().get("interpro/protein", accession, {"page_size": "200"})
    return parse.interpro_matches(body, accession, limit)


@clauz3.ensures(lambda result: len(result) == 1)
@deal.has("network", "io", "global", "import")
@clauz3.trusted
@performs(lambda: ChemblMoleculeQuery())
def chembl_molecule(chembl_id: str) -> list[Molecule]:
    """Return the ChEMBL molecule ``chembl_id`` (``CHEMBL25``) as one row.

    Raises if there is no such molecule, including when the id belongs to
    another kind of ChEMBL record.
    """
    parse.check_id(chembl_id, parse.CHEMBL_ID)
    body = default_client().get("chembl/molecule", chembl_id, {})
    return parse.molecule(body, chembl_id)


@clauz3.ensures(lambda result: len(result) == 1)
@deal.has("network", "io", "global", "import")
@clauz3.trusted
@performs(lambda: ChemblTargetQuery())
def chembl_target(chembl_id: str) -> list[Target]:
    """Return the ChEMBL target ``chembl_id`` (``CHEMBL203``) as one row.

    Raises if there is no such target, including when the id belongs to
    another kind of ChEMBL record.
    """
    parse.check_id(chembl_id, parse.CHEMBL_ID)
    body = default_client().get("chembl/target", chembl_id, {})
    return parse.target(body, chembl_id)


@clauz3.requires(lambda activity_id: activity_id > 0, message="activity_id must be > 0")
@clauz3.ensures(lambda result: len(result) == 1)
@deal.has("network", "io", "global", "import")
@clauz3.trusted
@performs(lambda: ChemblActivityQuery())
def chembl_activity(activity_id: int) -> list[Activity]:
    """Return the ChEMBL activity ``activity_id`` as one row, or raise."""
    body = default_client().get("chembl/activity", str(activity_id), {})
    return parse.activity(body, activity_id)


def _activity_params(
    by: str, chembl_id: str, standard_type: str, limit: int
) -> dict[str, str]:
    parse.check_id(chembl_id, parse.CHEMBL_ID)
    params = {f"{by}_chembl_id": chembl_id, "limit": str(limit)}
    if standard_type != "any":
        params["standard_type"] = standard_type
    return params


@clauz3.requires(
    lambda by, chembl_id, standard_type, limit: by in ["molecule", "target"],
    message="by must be molecule or target",
)
@clauz3.requires(
    lambda by, chembl_id, standard_type, limit: standard_type in [
        "any", "AC50", "CC50", "EC50", "ED50", "GI50", "IC50", "Kd", "Ki", "MIC",
        "Potency",
    ],
    message="standard_type must be a supported measurement type or 'any'",
)  # fmt: skip
@clauz3.requires(
    lambda by, chembl_id, standard_type, limit: 1 <= limit and limit <= 1000,
    message="limit must be between 1 and 1000",
)
@clauz3.ensures(
    lambda by, chembl_id, standard_type, limit, result: len(result) <= limit
)
@deal.has("network", "io", "global", "import")
@clauz3.trusted
@performs(lambda: ChemblActivityQuery())
def chembl_activities(
    by: str, chembl_id: str, standard_type: str, limit: int
) -> list[Activity]:
    """Return the first ``limit`` activities of one molecule or target.

    ``by`` says whether ``chembl_id`` is a molecule or a target. This is a
    page, not necessarily every activity (EGFR has tens of thousands); use
    ``chembl_activity_count`` first to learn the total. An id with no
    activities, or unknown to ChEMBL, yields ``[]``.
    """
    params = _activity_params(by, chembl_id, standard_type, limit)
    body = default_client().get("chembl/activities", "", params)
    return parse.activities(body, by, chembl_id, standard_type, limit)


@clauz3.requires(
    lambda by, chembl_id, standard_type: by in ["molecule", "target"],
    message="by must be molecule or target",
)
@clauz3.requires(
    lambda by, chembl_id, standard_type: standard_type in [
        "any", "AC50", "CC50", "EC50", "ED50", "GI50", "IC50", "Kd", "Ki", "MIC",
        "Potency",
    ],
    message="standard_type must be a supported measurement type or 'any'",
)  # fmt: skip
@clauz3.ensures(lambda result: result >= 0)
@deal.has("network", "io", "global", "import")
@clauz3.trusted
@performs(lambda: ChemblActivityQuery())
def chembl_activity_count(by: str, chembl_id: str, standard_type: str) -> int:
    """Return how many activities one molecule or target has."""
    params = _activity_params(by, chembl_id, standard_type, 1)
    return parse.activity_count(default_client().get("chembl/activities", "", params))
