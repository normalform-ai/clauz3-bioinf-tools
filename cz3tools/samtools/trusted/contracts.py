"""samtools contracts: the state BAM files are left in, and region sizes.

Which files are read and written is covered by ``stdlib:filesystem``'s
contracts, and threads by biocore's ``threads_at_most``.

The state contracts describe each BAM as samtools effects last left it. They do
not see another library overwriting, moving or deleting the file afterwards.
Clauz3 cannot prove them when samtools runs in a loop over another effect's
results.
"""

from clauz3.paths import FilePath
from clauz3.spec import ConjunctionSpec, ContractSpec, contract, effect
from clauz3.spec import no_guarantees as core_no_guarantees

from cz3tools.samtools.trusted.effects import (
    Indexed,
    SortOrder,
    samtools_view_region,
)


@contract(description="No restrictions are imposed on samtools.")
def no_guarantees() -> ContractSpec:
    """Impose no samtools restrictions; other guarantees still apply."""
    return core_no_guarantees()


@contract(
    description=(
        "Every BAM file samtools writes is left sorted by coordinate (later changes "
        "by other tools are not checked)."
    )
)
def outputs_sorted() -> ContractSpec:
    """Guarantee each BAM written by samtools ends coordinate-sorted.

    Holds trivially if samtools writes no BAM; use ``sorted_and_indexed`` to
    require a particular file.
    """
    return SortOrder.final.all(
        lambda f: f.value == "coordinate" or f.value == "untouched"
    )


@contract(
    description=(
        "Every BAM file samtools writes is left sorted by coordinate, with an "
        "up-to-date index (later changes by other tools are not checked)."
    )
)
def outputs_sorted_and_indexed() -> ContractSpec:
    """Guarantee each BAM written by samtools ends sorted, then indexed.

    Holds trivially if samtools writes no BAM; use ``sorted_and_indexed`` to
    require a particular file.
    """
    return ConjunctionSpec(
        (
            SortOrder.final.all(
                lambda f: f.value == "coordinate" or f.value == "untouched"
            ),
            Indexed.final.all(lambda f: f.value == "yes" or f.value == "untouched"),
        )
    )


@contract(
    description=(
        "samtools writes the BAM file {bam} and leaves it sorted by coordinate, "
        "with an up-to-date index (later changes by other tools are not checked)."
    )
)
def sorted_and_indexed(bam: FilePath) -> ContractSpec:
    """Guarantee this file is produced, coordinate-sorted, and then indexed."""
    return ConjunctionSpec(
        (
            SortOrder.final[bam.value] == "coordinate",
            Indexed.final[bam.value] == "yes",
        )
    )


@contract(description="Each region samtools extracts is at most {bases} bases long.")
def region_length_at_most(bases: int) -> ContractSpec:
    """Bound ``end - start + 1`` for every ``samtools_view_region`` call."""
    return effect(samtools_view_region).all(lambda e: e.end - e.start + 1 <= bases)
