import clauz3
from cz3tools.remotedemo.trusted.effects import lookup

from cz3tools.biocore.trusted import contracts as biocore
from cz3tools.ncbi.trusted.effects import esearch


@clauz3.guarantee(biocore.only_services(["ncbi", "demo"]))
def main() -> None:
    esearch("gene", "TP53[sym]", 5)
    lookup("entries")
