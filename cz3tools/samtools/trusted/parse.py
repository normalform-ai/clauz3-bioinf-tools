"""Pure parsing of samtools output, and the row it returns."""

import json
from typing import Any

import clauz3


class SamtoolsError(ValueError):
    """The BAM does not contain what was asked for, or output is unexpected."""


class Flagstat(clauz3.Row):
    """Read counts for the reads that passed, or failed, the platform's QC flag.

    A read with several alignments is counted once per alignment, except in the
    ``primary`` counts. Percentages are left out: rows cannot hold floats.
    """

    qc_passed: bool
    total: int
    primary: int
    secondary: int
    supplementary: int
    duplicates: int
    primary_duplicates: int
    mapped: int
    primary_mapped: int
    paired: int
    read1: int
    read2: int
    properly_paired: int
    both_mapped: int
    singletons: int
    mate_on_other_contig: int
    mate_on_other_contig_mapq5: int


#: Each count column and its name in ``samtools flagstat -O json``.
FLAGSTAT_KEYS = {
    "total": "total",
    "primary": "primary",
    "secondary": "secondary",
    "supplementary": "supplementary",
    "duplicates": "duplicates",
    "primary_duplicates": "primary duplicates",
    "mapped": "mapped",
    "primary_mapped": "primary mapped",
    "paired": "paired in sequencing",
    "read1": "read1",
    "read2": "read2",
    "properly_paired": "properly paired",
    "both_mapped": "with itself and mate mapped",
    "singletons": "singletons",
    "mate_on_other_contig": "with mate mapped to a different chr",
    "mate_on_other_contig_mapq5": "with mate mapped to a different chr (mapQ >= 5)",
}


def flagstat_rows(output: str) -> list[Flagstat]:
    """The passed row, then the failed row."""
    report = json.loads(output)
    return [
        _flagstat_row(report["QC-passed reads"], True),
        _flagstat_row(report["QC-failed reads"], False),
    ]


def _flagstat_row(counts: dict[str, Any], qc_passed: bool) -> Flagstat:
    values = {column: counts[key] for column, key in FLAGSTAT_KEYS.items()}
    wrong = {k: v for k, v in values.items() if type(v) is not int or v < 0}
    if wrong:
        raise SamtoolsError(f"flagstat reported counts that are not numbers: {wrong}")
    return Flagstat(qc_passed=qc_passed, **values)


def contig_lengths(header: str) -> dict[str, int]:
    r"""Contig lengths from a SAM header.

    >>> contig_lengths("@HD\tVN:1.6\n@SQ\tSN:chr1\tLN:1000\n@SQ\tLN:5\tSN:HLA:1\n")
    {'chr1': 1000, 'HLA:1': 5}
    """
    lengths = {}
    for line in header.splitlines():
        kind, *fields = line.split("\t")
        if kind == "@SQ":
            tags = dict(field.split(":", 1) for field in fields)
            lengths[tags["SN"]] = int(tags["LN"])
    return lengths


def check_region(header: str, contig: str, start: int) -> None:
    r"""Raise unless the region starts inside a contig of this BAM.

    samtools itself reports success and writes no reads.

    >>> check_region("@SQ\tSN:chr1\tLN:1000", "1", 5)
    Traceback (most recent call last):
    ...
    cz3tools.samtools.trusted.parse.SamtoolsError: no contig '1'; it has ['chr1']
    """
    lengths = contig_lengths(header)
    if contig not in lengths:
        raise SamtoolsError(f"no contig {contig!r}; it has {list(lengths)[:30]}")
    if start > lengths[contig]:
        raise SamtoolsError(
            f"start {start} is past the end of {contig!r} ({lengths[contig]} bases)"
        )
