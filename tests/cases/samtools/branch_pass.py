import clauz3

from cz3tools.samtools.trusted import contracts as st
from cz3tools.samtools.trusted.effects import (
    samtools_flagstat,
    samtools_index,
    samtools_sort,
)


@clauz3.guarantee(st.outputs_sorted_and_indexed())
def main() -> None:
    for stats in samtools_flagstat("data/a.bam", 2):
        print(stats.total)
    samtools_sort("data/a.bam", "results/a.bam", "coordinate", 4)
    samtools_index("results/a.bam", "results/a.bam.bai", 4)
