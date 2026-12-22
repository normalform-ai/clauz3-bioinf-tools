import clauz3
from cz3tools.filesystem.trusted import contracts as fs

from cz3tools.samtools.trusted.effects import samtools_flagstat


@clauz3.guarantee(fs.read_only())
def main() -> None:
    samtools_flagstat("data/a.bam", 1)
