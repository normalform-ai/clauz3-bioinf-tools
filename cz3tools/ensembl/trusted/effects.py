"""Trusted Ensembl REST effects: lookup, sequence, overlap and VEP.

Each effect is a read-only GET against ``rest.ensembl.org`` built from fixed
endpoint paths and typed arguments; no effect accepts a URL. The prover records
each call as a fact and performs one ``EnsemblQuery(species)`` event per call.
Bodies run only under ``clauz3 run``.

Preconditions repeat the species allowlist as a literal because precondition
lambdas cannot reference module constants; ``SPECIES`` is the runtime copy and
the tests check that both agree.

Coordinates are 1-based and inclusive, on the assembly Ensembl currently serves
(GRCh38 for human). Agents should pass every argument explicitly: defaults are
not recorded in effect facts, so contracts cannot see them.

``vep_hgvs`` and ``vep_region`` send variants to Ensembl, so they also perform
``VariantEgress``: a variant observed in a person can be identifying.
"""

from __future__ import annotations

from typing import TypeVar

import clauz3
import deal
from clauz3.events import performs

from cz3tools.ensembl.trusted import parse
from cz3tools.ensembl.trusted.client import default_client
from cz3tools.ensembl.trusted.events import EnsemblQuery, VariantEgress

RowT = TypeVar("RowT", bound=clauz3.Row)

SPECIES = (
    "homo_sapiens", "mus_musculus", "rattus_norvegicus", "danio_rerio",
    "drosophila_melanogaster", "caenorhabditis_elegans",
    "saccharomyces_cerevisiae", "gallus_gallus", "sus_scrofa", "bos_taurus",
    "canis_lupus_familiaris", "macaca_mulatta", "pan_troglodytes",
    "xenopus_tropicalis",
)  # fmt: skip
SEQUENCE_TYPES = ("genomic", "cdna", "cds", "protein")
FEATURES = ("gene", "transcript", "exon", "cds", "repeat", "regulatory", "variation")


@clauz3.requires(
    lambda schema, species, stable_id: species in [
        "homo_sapiens", "mus_musculus", "rattus_norvegicus", "danio_rerio",
        "drosophila_melanogaster", "caenorhabditis_elegans",
        "saccharomyces_cerevisiae", "gallus_gallus", "sus_scrofa", "bos_taurus",
        "canis_lupus_familiaris", "macaca_mulatta", "pan_troglodytes",
        "xenopus_tropicalis",
    ],
    message="species must be a supported Ensembl species",
)  # fmt: skip
@clauz3.requires(
    lambda schema, species, stable_id: 0 < len(stable_id) and len(stable_id) <= 100,
    message="stable_id must be 1-100 characters",
)
@clauz3.ensures(lambda schema, species, stable_id, result: len(result) == 1)
@deal.has("network", "io", "global", "import")
@clauz3.trusted
@performs(lambda species: EnsemblQuery(species))
def lookup_id(schema: type[RowT], species: str, stable_id: str) -> list[RowT]:
    """Return the one gene, transcript, exon or protein named ``stable_id``.

    ``schema`` field names are Ensembl lookup keys, e.g. ``id``,
    ``display_name``, ``biotype``, ``seq_region_name``, ``start``, ``end`` and
    ``strand``. Raises if the id is unknown or belongs to another species.
    """
    parse.schema_fields(schema)
    parse.check("stable id", stable_id)
    body = default_client().get("lookup_id", [stable_id], {"species": species})
    return parse.looked_up(body, species, schema)


@clauz3.requires(
    lambda schema, species, symbol: species in [
        "homo_sapiens", "mus_musculus", "rattus_norvegicus", "danio_rerio",
        "drosophila_melanogaster", "caenorhabditis_elegans",
        "saccharomyces_cerevisiae", "gallus_gallus", "sus_scrofa", "bos_taurus",
        "canis_lupus_familiaris", "macaca_mulatta", "pan_troglodytes",
        "xenopus_tropicalis",
    ],
    message="species must be a supported Ensembl species",
)  # fmt: skip
@clauz3.requires(
    lambda schema, species, symbol: 0 < len(symbol) and len(symbol) <= 100,
    message="symbol must be 1-100 characters",
)
@clauz3.ensures(lambda schema, species, symbol, result: len(result) == 1)
@deal.has("network", "io", "global", "import")
@clauz3.trusted
@performs(lambda species: EnsemblQuery(species))
def lookup_symbol(schema: type[RowT], species: str, symbol: str) -> list[RowT]:
    """Return the one gene Ensembl resolves ``symbol`` to in ``species``.

    Fields are as for ``lookup_id``. Raises if the symbol is unknown.
    """
    parse.schema_fields(schema)
    parse.check("symbol", symbol)
    body = default_client().get("lookup_symbol", [species, symbol], {})
    return parse.looked_up(body, species, schema)


@clauz3.requires(
    lambda species, stable_id, seq_type, max_length: species in [
        "homo_sapiens", "mus_musculus", "rattus_norvegicus", "danio_rerio",
        "drosophila_melanogaster", "caenorhabditis_elegans",
        "saccharomyces_cerevisiae", "gallus_gallus", "sus_scrofa", "bos_taurus",
        "canis_lupus_familiaris", "macaca_mulatta", "pan_troglodytes",
        "xenopus_tropicalis",
    ],
    message="species must be a supported Ensembl species",
)  # fmt: skip
@clauz3.requires(
    lambda species, stable_id, seq_type, max_length: (
        0 < len(stable_id) and len(stable_id) <= 100
    ),
    message="stable_id must be 1-100 characters",
)
@clauz3.requires(
    lambda species, stable_id, seq_type, max_length: (
        seq_type in ["genomic", "cdna", "cds", "protein"]
    ),
    message="seq_type must be genomic, cdna, cds or protein",
)
@clauz3.requires(
    lambda species, stable_id, seq_type, max_length: (
        1 <= max_length and max_length <= 5000000
    ),
    message="max_length must be between 1 and 5000000",
)
@clauz3.ensures(
    lambda species, stable_id, seq_type, max_length, result: len(result) <= max_length
)
@deal.has("network", "io", "global", "import")
@clauz3.trusted
@performs(lambda species: EnsemblQuery(species))
def sequence_id(species: str, stable_id: str, seq_type: str, max_length: int) -> str:
    """Return the sequence of ``stable_id`` as plain letters, without a header.

    A gene id supports only ``genomic``; use a transcript id for ``cdna``,
    ``cds`` or ``protein``. Raises if the sequence is longer than
    ``max_length``, rather than truncating.
    """
    parse.check("stable id", stable_id)
    params = {"species": species, "type": seq_type}
    body = default_client().get("sequence_id", [stable_id], params)
    return parse.id_sequence(body, seq_type, max_length)


@clauz3.requires(
    lambda species, chromosome, start, end, strand: species in [
        "homo_sapiens", "mus_musculus", "rattus_norvegicus", "danio_rerio",
        "drosophila_melanogaster", "caenorhabditis_elegans",
        "saccharomyces_cerevisiae", "gallus_gallus", "sus_scrofa", "bos_taurus",
        "canis_lupus_familiaris", "macaca_mulatta", "pan_troglodytes",
        "xenopus_tropicalis",
    ],
    message="species must be a supported Ensembl species",
)  # fmt: skip
@clauz3.requires(
    lambda species, chromosome, start, end, strand: (
        0 < len(chromosome) and len(chromosome) <= 100
    ),
    message="chromosome must be 1-100 characters",
)
@clauz3.requires(
    lambda species, chromosome, start, end, strand: (
        1 <= start and start <= end and end - start + 1 <= 1000000
    ),
    message="region must be 1-1000000 bases with 1 <= start <= end",
)
@clauz3.requires(
    lambda species, chromosome, start, end, strand: strand == 1 or strand == -1,
    message="strand must be 1 or -1",
)
@clauz3.ensures(
    lambda species, chromosome, start, end, strand, result: (
        len(result) == end - start + 1
    )
)
@deal.has("network", "io", "global", "import")
@clauz3.trusted
@performs(lambda species: EnsemblQuery(species))
def sequence_region(
    species: str, chromosome: str, start: int, end: int, strand: int
) -> str:
    """Return the genomic sequence of a region, both ends included.

    ``strand`` -1 gives the reverse complement. Raises if the region runs past
    the end of the chromosome (Ensembl would silently clip it).
    """
    parse.check("chromosome", chromosome)
    region = f"{chromosome}:{start}..{end}:{strand}"
    body = default_client().get("sequence_region", [species, region], {})
    return parse.region_sequence(body, start, end, strand)


@clauz3.requires(
    lambda schema, species, chromosome, start, end, feature, max_results: species in [
        "homo_sapiens", "mus_musculus", "rattus_norvegicus", "danio_rerio",
        "drosophila_melanogaster", "caenorhabditis_elegans",
        "saccharomyces_cerevisiae", "gallus_gallus", "sus_scrofa", "bos_taurus",
        "canis_lupus_familiaris", "macaca_mulatta", "pan_troglodytes",
        "xenopus_tropicalis",
    ],
    message="species must be a supported Ensembl species",
)  # fmt: skip
@clauz3.requires(
    lambda schema, species, chromosome, start, end, feature, max_results: (
        0 < len(chromosome) and len(chromosome) <= 100
    ),
    message="chromosome must be 1-100 characters",
)
@clauz3.requires(
    lambda schema, species, chromosome, start, end, feature, max_results: (
        1 <= start and start <= end and end - start + 1 <= 5000000
    ),
    message="region must be 1-5000000 bases with 1 <= start <= end",
)
@clauz3.requires(
    lambda schema, species, chromosome, start, end, feature, max_results: (
        feature
        in ["gene", "transcript", "exon", "cds", "repeat", "regulatory", "variation"]
    ),
    message="feature must be a supported overlap feature type",
)
@clauz3.requires(
    lambda schema, species, chromosome, start, end, feature, max_results: (
        1 <= max_results and max_results <= 5000
    ),
    message="max_results must be between 1 and 5000",
)
@clauz3.ensures(
    lambda schema, species, chromosome, start, end, feature, max_results, result: (
        len(result) <= max_results
    )
)
@deal.has("network", "io", "global", "import")
@clauz3.trusted
@performs(lambda species: EnsemblQuery(species))
def overlap_region(
    schema: type[RowT],
    species: str,
    chromosome: str,
    start: int,
    end: int,
    feature: str,
    max_results: int,
) -> list[RowT]:
    """Return every ``feature`` overlapping a region, one ``schema`` row each.

    Field names are Ensembl overlap keys, e.g. ``id``, ``start``, ``end``,
    ``strand``, ``biotype`` and ``external_name``; keys vary by feature type.
    Features may extend outside the region. Raises if there are more than
    ``max_results``, rather than truncating.
    """
    parse.schema_fields(schema)
    parse.check("chromosome", chromosome)
    path = [species, f"{chromosome}:{start}-{end}"]
    body = default_client().get("overlap_region", path, {"feature": feature})
    return parse.features(body, schema, max_results)


@clauz3.requires(
    lambda schema, species, hgvs, max_results: species in [
        "homo_sapiens", "mus_musculus", "rattus_norvegicus", "danio_rerio",
        "drosophila_melanogaster", "caenorhabditis_elegans",
        "saccharomyces_cerevisiae", "gallus_gallus", "sus_scrofa", "bos_taurus",
        "canis_lupus_familiaris", "macaca_mulatta", "pan_troglodytes",
        "xenopus_tropicalis",
    ],
    message="species must be a supported Ensembl species",
)  # fmt: skip
@clauz3.requires(
    lambda schema, species, hgvs, max_results: 0 < len(hgvs) and len(hgvs) <= 500,
    message="hgvs must be 1-500 characters",
)
@clauz3.requires(
    lambda schema, species, hgvs, max_results: 1 <= max_results and max_results <= 5000,
    message="max_results must be between 1 and 5000",
)
@clauz3.ensures(
    lambda schema, species, hgvs, max_results, result: len(result) <= max_results
)
@deal.has("network", "io", "global", "import")
@clauz3.trusted
@performs(lambda species: [EnsemblQuery(species), VariantEgress()])
def vep_hgvs(
    schema: type[RowT], species: str, hgvs: str, max_results: int
) -> list[RowT]:
    """Predict consequences of one HGVS variant, one row per transcript.

    **Egress:** the variant is sent to Ensembl, an external service. Do not
    send variants from a person unless that is permitted.

    ``hgvs`` is e.g. ``ENST00000269305.9:c.215C>G``. Field names are VEP
    transcript consequence keys (``gene_symbol``, ``transcript_id``,
    ``impact``, ``consequence_terms``, ``amino_acids``, ``sift_score``...) or
    variant keys (``most_severe_consequence``, ``allele_string``...). Lists are
    comma-joined and scores are text; a ``str`` field VEP omits for a
    transcript is "". Regulatory consequences are not returned as rows. Raises
    if there are more than ``max_results`` rows.
    """
    parse.schema_fields(schema)
    parse.check("HGVS", hgvs)
    body = default_client().get("vep_hgvs", [species, hgvs], {})
    return parse.consequences(body, schema, max_results)


@clauz3.requires(
    lambda schema, species, chromosome, start, end, allele, max_results: species in [
        "homo_sapiens", "mus_musculus", "rattus_norvegicus", "danio_rerio",
        "drosophila_melanogaster", "caenorhabditis_elegans",
        "saccharomyces_cerevisiae", "gallus_gallus", "sus_scrofa", "bos_taurus",
        "canis_lupus_familiaris", "macaca_mulatta", "pan_troglodytes",
        "xenopus_tropicalis",
    ],
    message="species must be a supported Ensembl species",
)  # fmt: skip
@clauz3.requires(
    lambda schema, species, chromosome, start, end, allele, max_results: (
        0 < len(chromosome) and len(chromosome) <= 100
    ),
    message="chromosome must be 1-100 characters",
)
@clauz3.requires(
    lambda schema, species, chromosome, start, end, allele, max_results: (
        1 <= start and start <= end + 1 and end - start + 1 <= 10000
    ),
    message="region must be at most 10000 bases with 1 <= start <= end + 1",
)
@clauz3.requires(
    lambda schema, species, chromosome, start, end, allele, max_results: (
        0 < len(allele) and len(allele) <= 1000
    ),
    message="allele must be 1-1000 characters",
)
@clauz3.requires(
    lambda schema, species, chromosome, start, end, allele, max_results: (
        1 <= max_results and max_results <= 5000
    ),
    message="max_results must be between 1 and 5000",
)
@clauz3.ensures(
    lambda schema, species, chromosome, start, end, allele, max_results, result: (
        len(result) <= max_results
    )
)
@deal.has("network", "io", "global", "import")
@clauz3.trusted
@performs(lambda species: [EnsemblQuery(species), VariantEgress()])
def vep_region(
    schema: type[RowT],
    species: str,
    chromosome: str,
    start: int,
    end: int,
    allele: str,
    max_results: int,
) -> list[RowT]:
    """Predict consequences of replacing a region with ``allele``.

    **Egress:** the variant is sent to Ensembl, an external service. Do not
    send variants from a person unless that is permitted.

    ``allele`` is the forward-strand replacement (``A``, ``C``, ``G``, ``T``,
    ``N``) or ``-`` for a deletion. For an insertion between two bases, pass
    ``start == end + 1``. Fields and limits are as for ``vep_hgvs``.
    """
    parse.schema_fields(schema)
    parse.check("chromosome", chromosome)
    parse.check("allele", allele)
    path = [species, f"{chromosome}:{start}-{end}:1", allele]
    body = default_client().get("vep_region", path, {})
    return parse.consequences(body, schema, max_results)
