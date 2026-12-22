import clauz3

from cz3tools.ebi.trusted import contracts as ebi
from cz3tools.ebi.trusted.effects import quickgo_annotation_count


@clauz3.guarantee(ebi.only_proteins(["P04637"]))
def main(accession: str) -> None:
    print(quickgo_annotation_count(accession, "any"))
