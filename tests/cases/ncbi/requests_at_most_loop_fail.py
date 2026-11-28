import clauz3

from cz3tools.ncbi.trusted import contracts as ncbi
from cz3tools.ncbi.trusted.effects import elink, esearch


@clauz3.guarantee(ncbi.requests_at_most(3))
def main() -> None:
    for uid in esearch("gene", "BRCA1[sym]", 3):
        print(elink("gene", "pubmed", "gene_pubmed", uid, 10))
