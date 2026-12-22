"""Record shapes returned by EBI effects.

Row fields can only be ``str``, ``int`` or ``bool``. Decimal measurements are
therefore strings exactly as the service wrote them (``"41.0"``), and a value
the service reports as null is ``""``.
"""

import clauz3


class GoTerm(clauz3.Row):
    """A Gene Ontology term; ``aspect`` is e.g. ``biological_process``."""

    go_id: str
    name: str
    aspect: str
    definition: str
    is_obsolete: bool


class GoAnnotation(clauz3.Row):
    """One GO annotation. ``qualifier`` starts with ``NOT|`` when negated."""

    accession: str
    symbol: str
    qualifier: str
    go_id: str
    go_name: str
    aspect: str
    evidence: str
    eco_id: str
    reference: str
    assigned_by: str
    taxon_id: int


class InterProEntry(clauz3.Row):
    """An InterPro entry. ``go_ids`` and ``signatures`` are comma-separated."""

    accession: str
    name: str
    short_name: str
    type: str
    go_ids: str
    signatures: str


class InterProMatch(clauz3.Row):
    """One matched region of a protein, in 1-based inclusive residues."""

    accession: str
    name: str
    type: str
    start: int
    end: int


class Molecule(clauz3.Row):
    """A ChEMBL molecule; structure fields are ``""`` for most biologics."""

    chembl_id: str
    name: str
    molecule_type: str
    max_phase: str
    formula: str
    molecular_weight: str
    smiles: str
    inchi_key: str


class Target(clauz3.Row):
    """A ChEMBL target; ``uniprot_accessions`` is comma-separated."""

    chembl_id: str
    name: str
    target_type: str
    organism: str
    uniprot_accessions: str


class Activity(clauz3.Row):
    """One ChEMBL bioactivity measurement with its standardized value."""

    activity_id: int
    molecule_chembl_id: str
    target_chembl_id: str
    assay_chembl_id: str
    document_chembl_id: str
    assay_type: str
    standard_type: str
    standard_relation: str
    standard_value: str
    standard_units: str
    pchembl_value: str
    data_validity_comment: str
