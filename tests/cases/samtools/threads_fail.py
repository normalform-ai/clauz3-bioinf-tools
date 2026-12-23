import clauz3

from cz3tools.biocore.trusted import contracts as biocore
from cz3tools.samtools.trusted.effects import samtools_sort


@clauz3.guarantee(biocore.threads_at_most(2))
def main() -> None:
    samtools_sort("data/a.bam", "results/a.bam", "coordinate", 4)
