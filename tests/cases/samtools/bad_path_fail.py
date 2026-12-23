import clauz3

from cz3tools.samtools.trusted import contracts as st
from cz3tools.samtools.trusted.effects import samtools_sort


@clauz3.guarantee(st.no_guarantees())
def main() -> None:
    samtools_sort("data/a.bam", "results/../a.bam", "coordinate", 4)
