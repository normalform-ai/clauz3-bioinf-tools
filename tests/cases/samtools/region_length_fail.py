import clauz3

from cz3tools.samtools.trusted import contracts as st
from cz3tools.samtools.trusted.effects import samtools_view_region


@clauz3.guarantee(st.region_length_at_most(999))
def main() -> None:
    samtools_view_region(
        "results/a.bam", "results/a.bam.bai", "results/r.bam", "chr1", 1001, 2000, 20, 2
    )
