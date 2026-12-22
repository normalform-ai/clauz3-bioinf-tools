import clauz3

from cz3tools.samtools.trusted import contracts as st
from cz3tools.samtools.trusted.effects import samtools_index, samtools_sort


@clauz3.guarantee(st.outputs_sorted_and_indexed())
@clauz3.guarantee(st.sorted_and_indexed(clauz3.FilePath("results/b.bam")))
def main() -> None:
    for name in ["a", "b"]:
        bam = "results/" + name + ".bam"
        samtools_sort("data/" + name + ".bam", bam, "coordinate", 4)
        samtools_index(bam, bam + ".bai", 4)
