import clauz3
from cz3tools.filesystem.trusted import contracts as fs

from cz3tools.samtools.trusted.effects import samtools_sort


@clauz3.guarantee(fs.only_writes_files_under(clauz3.DirectoryPath("results")))
def main() -> None:
    samtools_sort("data/a.bam", "data/sorted.bam", "coordinate", 4)
