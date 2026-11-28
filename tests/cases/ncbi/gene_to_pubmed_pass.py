import clauz3

from cz3tools.ncbi.trusted import contracts as ncbi
from cz3tools.ncbi.trusted.effects import efetch, elink


@clauz3.guarantee(ncbi.only_databases(["gene", "pubmed"]))
@clauz3.guarantee(ncbi.requests_at_most(2))
@clauz3.guarantee(ncbi.ids_per_request_at_most(100))
def main() -> None:
    pmids = elink("gene", "pubmed", "gene_pubmed", "7157", 100)
    if pmids:
        print(efetch("pubmed", list(pmids), "abstract", "text"))
