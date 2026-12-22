import clauz3

from cz3tools.samtools.trusted import contracts as st
from cz3tools.samtools.trusted.effects import samtools_index


@clauz3.guarantee(st.no_guarantees())
def main() -> None:
    samtools_index("results/a.bam", "elsewhere.bai", 1)
