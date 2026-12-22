"""What samtools effects do beyond reading and writing files."""

from cz3tools.biocore.trusted.events import Compute


class SamtoolsCompute(Compute):
    """samtools runs on this machine with ``threads`` threads."""

    tool = "samtools"
