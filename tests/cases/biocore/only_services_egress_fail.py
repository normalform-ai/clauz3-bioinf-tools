import clauz3
from cz3tools.remotedemo.trusted.effects import align_remotely

from cz3tools.biocore.trusted import contracts as biocore


@clauz3.guarantee(biocore.only_services(["ncbi"]))
def main() -> None:
    align_remotely("ACGT", "nt")
