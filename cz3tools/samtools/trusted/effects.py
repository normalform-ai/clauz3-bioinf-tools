"""Trusted samtools effects: sort, index, extract a region, and count reads.

One effect per operation, with every file its own parameter. Each file is
declared with ``stdlib:filesystem``'s ``Read`` or ``Write``, so filesystem
policies cover samtools too, and the biocore runner mounts exactly those files.

Two fluents track each BAM path through a program:

- ``SortOrder``: ``"untouched"`` until samtools writes the file, then
  ``"coordinate"`` or ``"queryname"``;
- ``Indexed``: ``"untouched"``, then ``"no"`` when the BAM is written and
  ``"yes"`` when it is indexed. Rewriting a BAM makes its index stale, so it
  goes back to ``"no"``.

They follow samtools effects only. Another library overwriting the BAM is not
seen. Paths are compared as written, which is why ``is_tool_path`` allows one
spelling per relative path.
"""

import clauz3
import deal
from clauz3.events import performs
from clauz3.fluent import effect, fluent
from cz3tools.filesystem.trusted.events import Read, Write

from cz3tools.biocore.trusted.events import (
    Filtering,
    Indexing,
    Sorting,
    StatisticalCalculation,
)
from cz3tools.biocore.trusted.paths import is_tool_path
from cz3tools.biocore.trusted.ports import BAI, BAM, cli_tool
from cz3tools.biocore.trusted.runner import (
    Argument,
    Image,
    Input,
    Output,
    run_tool,
)
from cz3tools.samtools.trusted import parse
from cz3tools.samtools.trusted.events import SamtoolsCompute
from cz3tools.samtools.trusted.parse import Flagstat

SAMTOOLS = Image(
    repository="quay.io/biocontainers/samtools",
    digest="sha256:d9652375d1cccafca56738b2c7c4fe6c5234dd798af3c3874f96f5f49f92c8a1",
    package="samtools",
    version="1.25",
)

SortOrder = fluent("bam_sort_order", key=str, value=str, initial="untouched")
Indexed = fluent("bam_indexed", key=str, value=str, initial="untouched")


@clauz3.requires(
    lambda input_bam, output_bam, by, threads: (
        is_tool_path(input_bam) and is_tool_path(output_bam)
    ),
    message="paths must be plain: no ./, .., //, backslash, colon or comma",
)
@clauz3.requires(
    lambda input_bam, output_bam, by, threads: input_bam != output_bam,
    message="output_bam must differ from input_bam",
)
@clauz3.requires(
    lambda input_bam, output_bam, by, threads: by in ["coordinate", "queryname"],
    message="by must be coordinate or queryname",
)
@clauz3.requires(
    lambda input_bam, output_bam, by, threads: 1 <= threads and threads <= 64,
    message="threads must be between 1 and 64",
)
@deal.has("read", "write", "io", "syscall", "global")
@clauz3.trusted
@effect(
    lambda output_bam, by: [
        SortOrder.set(output_bam, by),
        Indexed.set(output_bam, "no"),
    ]
)
@performs(
    lambda input_bam, output_bam, threads: [
        Read(input_bam),
        Write(output_bam),
        Sorting(),
        SamtoolsCompute(threads),
    ]
)
def samtools_sort(input_bam: str, output_bam: str, by: str, threads: int) -> None:
    """Sort a BAM file by coordinate or by read name.

    ``by="queryname"`` uses samtools' natural order of names. Uses about 768 MB
    of memory per thread, and temporary space beside ``output_bam``.
    """
    order = ["-n"] if by == "queryname" else []
    options = ["--no-PG", "-O", "bam", "-T", "sorting", "-@", str(threads - 1)]
    command: list[Argument] = ["samtools", "sort", *order, *options]
    run_tool(SAMTOOLS, [*command, "-o", Output(output_bam), Input(input_bam)])


cli_tool(
    samtools_sort,
    image=SAMTOOLS,
    inputs={"input_bam": BAM},
    outputs={"output_bam": BAM},
)


@clauz3.requires(
    lambda input_bam, output_bai, threads: is_tool_path(input_bam),
    message="paths must be plain: no ./, .., //, backslash, colon or comma",
)
@clauz3.requires(
    lambda input_bam, output_bai, threads: output_bai == input_bam + ".bai",
    message="output_bai must be input_bam followed by .bai",
)
@clauz3.requires(
    lambda input_bam, output_bai, threads: 1 <= threads and threads <= 64,
    message="threads must be between 1 and 64",
)
@deal.has("read", "write", "io", "syscall", "global")
@clauz3.trusted
@effect(lambda input_bam: Indexed.set(input_bam, "yes"))
@performs(
    lambda input_bam, output_bai, threads: [
        Read(input_bam),
        Write(output_bai),
        Indexing(),
        SamtoolsCompute(threads),
    ]
)
def samtools_index(input_bam: str, output_bai: str, threads: int) -> None:
    """Write a BAI index for a coordinate-sorted BAM file.

    The index goes beside the BAM, where other tools look for it. Raises if the
    BAM is not coordinate-sorted; the prover cannot check that beforehand. BAI
    cannot index contigs longer than 512 Mbp.
    """
    command: list[Argument] = ["samtools", "index", "-b", "-@", str(threads - 1)]
    run_tool(SAMTOOLS, [*command, "-o", Output(output_bai), Input(input_bam)])


cli_tool(
    samtools_index,
    image=SAMTOOLS,
    inputs={"input_bam": BAM},
    outputs={"output_bai": BAI},
)


@clauz3.requires(
    lambda input_bam, input_bai, output_bam, contig, start, end, min_mapq, threads: (
        is_tool_path(input_bam) and is_tool_path(input_bai) and is_tool_path(output_bam)
    ),
    message="paths must be plain: no ./, .., //, backslash, colon or comma",
)
@clauz3.requires(
    lambda input_bam, input_bai, output_bam, contig, start, end, min_mapq, threads: (
        output_bam != input_bam and output_bam != input_bai
    ),
    message="output_bam must differ from the inputs",
)
@clauz3.requires(
    lambda input_bam, input_bai, output_bam, contig, start, end, min_mapq, threads: (
        len(contig) > 0 and "{" not in contig and "}" not in contig
    ),
    message="contig must be non-empty and contain no braces",
)
@clauz3.requires(
    lambda input_bam, input_bai, output_bam, contig, start, end, min_mapq, threads: (
        1 <= start and start <= end and end <= 536870912
    ),
    message="the region must satisfy 1 <= start <= end <= 536870912",
)
@clauz3.requires(
    lambda input_bam, input_bai, output_bam, contig, start, end, min_mapq, threads: (
        0 <= min_mapq and min_mapq <= 255
    ),
    message="min_mapq must be between 0 and 255",
)
@clauz3.requires(
    lambda input_bam, input_bai, output_bam, contig, start, end, min_mapq, threads: (
        1 <= threads and threads <= 64
    ),
    message="threads must be between 1 and 64",
)
@deal.has("read", "write", "io", "syscall", "global")
@clauz3.trusted
@effect(
    lambda output_bam: [
        SortOrder.set(output_bam, "coordinate"),
        Indexed.set(output_bam, "no"),
    ]
)
@performs(
    lambda input_bam, input_bai, output_bam, threads: [
        Read(input_bam),
        Read(input_bai),
        Write(output_bam),
        Filtering(),
        SamtoolsCompute(threads),
    ]
)
def samtools_view_region(
    input_bam: str,
    input_bai: str,
    output_bam: str,
    contig: str,
    start: int,
    end: int,
    min_mapq: int,
    threads: int,
) -> None:
    """Write the reads overlapping one region to a new BAM file.

    ``start`` and ``end`` are 1-based and inclusive; an ``end`` past the contig
    means its end. Reads with mapping quality below ``min_mapq`` are dropped (0
    keeps all). ``input_bai`` must be the index of ``input_bam``. The output
    stays coordinate-sorted. Raises if the BAM has no such contig or it ends
    before ``start``. A region without reads gives a BAM without reads.
    """
    header = run_tool(SAMTOOLS, ["samtools", "head", Input(input_bam)])
    parse.check_region(header, contig, start)
    options = ["--no-PG", "-b", "-@", str(threads - 1), "-q", str(min_mapq)]
    command: list[Argument] = ["samtools", "view", *options]
    files: list[Argument] = [
        "-o",
        Output(output_bam),
        "-X",
        Input(input_bam),
        Input(input_bai),
    ]
    run_tool(SAMTOOLS, [*command, *files, f"{{{contig}}}:{start}-{end}"])


cli_tool(
    samtools_view_region,
    image=SAMTOOLS,
    inputs={"input_bam": BAM, "input_bai": BAI},
    outputs={"output_bam": BAM},
)


@clauz3.requires(
    lambda input_bam, threads: is_tool_path(input_bam),
    message="paths must be plain: no ./, .., //, backslash, colon or comma",
)
@clauz3.requires(
    lambda input_bam, threads: 1 <= threads and threads <= 64,
    message="threads must be between 1 and 64",
)
@clauz3.ensures(lambda result: len(result) == 2)
@deal.has("read", "write", "io", "syscall", "global")
@clauz3.trusted
@performs(
    lambda input_bam, threads: [
        Read(input_bam),
        StatisticalCalculation(),
        SamtoolsCompute(threads),
    ]
)
def samtools_flagstat(input_bam: str, threads: int) -> list[Flagstat]:
    """Count reads by category: one row for reads that passed QC, one for the rest."""
    options = ["-O", "json", "-@", str(threads - 1)]
    output = run_tool(SAMTOOLS, ["samtools", "flagstat", *options, Input(input_bam)])
    return parse.flagstat_rows(output)


cli_tool(samtools_flagstat, image=SAMTOOLS, inputs={"input_bam": BAM}, outputs={})
