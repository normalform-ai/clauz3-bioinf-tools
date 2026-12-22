import clauz3
from cz3tools.remotedemo.trusted.effects import unnamed_service

from cz3tools.biocore.trusted import contracts as biocore


@clauz3.guarantee(biocore.only_services(["ncbi", "demo"]))
def main() -> None:
    unnamed_service("entries")
