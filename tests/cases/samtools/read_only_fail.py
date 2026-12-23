import clauz3
from cz3tools.filesystem.trusted import contracts as fs

from cz3tools.samtools.trusted.effects import samtools_index


@clauz3.guarantee(fs.read_only())
def main() -> None:
    samtools_index("results/a.bam", "results/a.bam.bai", 4)
