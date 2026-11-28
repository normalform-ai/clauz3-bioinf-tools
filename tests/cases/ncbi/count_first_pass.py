import clauz3

from cz3tools.ncbi.trusted import contracts as ncbi
from cz3tools.ncbi.trusted.effects import esearch, esearch_count


@clauz3.guarantee(ncbi.searches_at_most(2))
@clauz3.guarantee(ncbi.search_page_at_most(100))
def main() -> None:
    total = esearch_count("clinvar", "BRCA2[gene] AND pathogenic[clinsig]")
    if total <= 100:
        print(esearch("clinvar", "BRCA2[gene] AND pathogenic[clinsig]", 100))
    else:
        print(total, "variants; too many to list")
