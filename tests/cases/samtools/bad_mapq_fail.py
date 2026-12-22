import clauz3

from cz3tools.samtools.trusted import contracts as st
from cz3tools.samtools.trusted.effects import samtools_view_region


@clauz3.guarantee(st.no_guarantees())
def main() -> None:
    samtools_view_region("a.bam", "a.bam.bai", "b.bam", "chr1", 1, 9, 300, 1)
