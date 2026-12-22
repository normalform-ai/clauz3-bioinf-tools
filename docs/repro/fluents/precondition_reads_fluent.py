"""Should prove: the BAM is sorted before it is indexed."""

from cz3tools.bam.trusted.effects import index, sort


def main() -> None:
    sort("in.bam", "out.bam")
    index("out.bam")
