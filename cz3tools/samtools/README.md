# samtools

Sort, index, subset and count reads in local BAM files with samtools 1.25.

## Effects

| Effect | Does | Reads | Writes |
|---|---|---|---|
| `samtools_sort(input_bam, output_bam, by, threads)` | sort by `"coordinate"` or `"queryname"` | `input_bam` | `output_bam` |
| `samtools_index(input_bam, output_bai, threads)` | write the BAI index; `output_bai` must be `input_bam` + `.bai` | `input_bam` | `output_bai` |
| `samtools_view_region(input_bam, input_bai, output_bam, contig, start, end, min_mapq, threads)` | keep reads overlapping one region (1-based, inclusive) with at least `min_mapq` | `input_bam`, `input_bai` | `output_bam` |
| `samtools_flagstat(input_bam, threads)` | return two `Flagstat` rows of read counts: `qc_passed` true, then false | `input_bam` | nothing |

`threads` is 1-64. Output directories must exist, and an existing output file is
replaced when the tool succeeds. Write paths plainly: no leading `./`, no `..`,
`//`, backslash, colon or comma.

Effects raise when:

- samtools fails, including when asked to index a BAM that is not
  coordinate-sorted;
- the BAM has no such contig, or the region starts past its end. samtools alone
  would report success and write an empty file.

A valid region with no reads gives a BAM with no reads.

## Contracts

| Contract | Guarantees |
|---|---|
| `outputs_sorted()` | every BAM samtools writes is left coordinate-sorted |
| `outputs_sorted_and_indexed()` | and also indexed after its last change |
| `sorted_and_indexed(FilePath("results/a.bam"))` | this file is written, sorted and indexed |
| `region_length_at_most(bases)` | each extracted region is at most this long |
| `no_guarantees()` | no restriction |

Combine them with the filesystem contracts for paths (`only_writes_files_under`,
`only_reads_files`) and biocore's `threads_at_most`.

Limits of the three sorted/indexed contracts:

- They follow samtools effects only. They still hold if another library
  overwrites, moves or deletes the BAM afterwards.
- They compare paths as written, so a relative and an absolute path to one file
  count as two files.
- They cannot be proved when samtools runs in a loop over another effect's
  results. A loop over a literal list works.
- They say how the program ends. That each BAM is sorted *before* it is indexed
  is checked by samtools when the program runs.

## Example

```python
import clauz3
from cz3tools.filesystem.trusted import contracts as fs

from cz3tools.samtools.trusted import contracts as samtools
from cz3tools.samtools.trusted.effects import samtools_index, samtools_sort


@clauz3.guarantee(samtools.outputs_sorted_and_indexed())
@clauz3.guarantee(fs.only_writes_files_under(clauz3.DirectoryPath("results")))
def main() -> None:
    samtools_sort("data/a.bam", "results/a.bam", "coordinate", 4)
    samtools_index("results/a.bam", "results/a.bam.bai", 4)
```

See [biocore](../biocore/README.md) for how tools are isolated and how to choose
the container program.
