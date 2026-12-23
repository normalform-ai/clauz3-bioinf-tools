import clauz3

from cz3tools.samtools.trusted import contracts as st
from cz3tools.samtools.trusted.effects import samtools_index, samtools_sort


@clauz3.guarantee(st.outputs_sorted_and_indexed())
def main() -> None:
    samtools_sort("data/a.bam", "results/a.bam", "coordinate", 4)
    samtools_index("results/a.bam", "results/a.bam.bai", 4)
    samtools_sort("data/b.bam", "results/a.bam", "coordinate", 4)
