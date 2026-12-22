import clauz3

from cz3tools.biocore.trusted import contracts as biocore


@clauz3.guarantee(biocore.no_remote_calls())
def main() -> None:
    print("local only")
