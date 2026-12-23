"""Should not prove: the sorted file is overwritten afterwards."""

import clauz3
from cz3tools.bam.trusted import contracts as bam
from cz3tools.bam.trusted.effects import overwrite, sort


@clauz3.guarantee(bam.sorted_at_end("out.bam"))
def main() -> None:
    sort("in.bam", "out.bam")
    overwrite("out.bam")
