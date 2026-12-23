import clauz3
from cz3tools.filesystem.trusted import contracts as fs

from cz3tools.biocore.trusted import contracts as biocore
from cz3tools.samtools.trusted import contracts as st
from cz3tools.samtools.trusted.effects import (
    samtools_flagstat,
    samtools_index,
    samtools_sort,
    samtools_view_region,
)


@clauz3.guarantee(st.outputs_sorted_and_indexed())
@clauz3.guarantee(st.sorted_and_indexed(clauz3.FilePath("results/a.bam")))
@clauz3.guarantee(fs.only_writes_files_under(clauz3.DirectoryPath("results")))
@clauz3.guarantee(
    fs.only_reads_files(
        [
            clauz3.FilePath("data/a.bam"),
            clauz3.FilePath("results/a.bam"),
            clauz3.FilePath("results/a.bam.bai"),
            clauz3.FilePath("results/r.bam"),
        ]
    )
)
@clauz3.guarantee(st.region_length_at_most(1000))
@clauz3.guarantee(biocore.threads_at_most(4))
def main() -> None:
    samtools_sort("data/a.bam", "results/a.bam", "coordinate", 4)
    samtools_index("results/a.bam", "results/a.bam.bai", 4)
    samtools_view_region(
        "results/a.bam", "results/a.bam.bai", "results/r.bam", "chr1", 1001, 2000, 20, 2
    )
    samtools_index("results/r.bam", "results/r.bam.bai", 4)
    for stats in samtools_flagstat("results/a.bam", 2):
        if stats.qc_passed:
            print(stats.mapped, stats.total)
