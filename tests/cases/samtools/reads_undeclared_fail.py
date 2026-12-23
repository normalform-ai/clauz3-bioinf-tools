import clauz3
from cz3tools.filesystem.trusted import contracts as fs

from cz3tools.samtools.trusted.effects import samtools_flagstat


@clauz3.guarantee(fs.only_reads_files([clauz3.FilePath("data/b.bam")]))
def main() -> None:
    samtools_flagstat("data/a.bam", 1)
