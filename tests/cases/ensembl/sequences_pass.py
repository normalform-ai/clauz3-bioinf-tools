import clauz3

from cz3tools.ensembl.trusted import contracts as ensembl
from cz3tools.ensembl.trusted.effects import sequence_id, sequence_region


@clauz3.guarantee(ensembl.only_species(["homo_sapiens"]))
@clauz3.guarantee(ensembl.requests_at_most(2))
@clauz3.guarantee(ensembl.region_length_at_most(101))
@clauz3.guarantee(ensembl.id_sequence_length_at_most(1000))
def main() -> None:
    protein = sequence_id("homo_sapiens", "ENST00000269305", "protein", 1000)
    assert len(protein) <= 1000
    dna = sequence_region("homo_sapiens", "17", 7676000, 7676100, -1)
    assert len(dna) == 101
