"""samtools effects: refusals and parsing offline, and real runs under ``live``."""

from __future__ import annotations

import json
import shutil
from pathlib import Path

import deal
import pytest

from cz3tools.biocore.trusted import runner
from cz3tools.biocore.trusted.runner import Input, Output, ToolError, run_tool
from cz3tools.samtools.trusted import parse
from cz3tools.samtools.trusted.effects import (
    SAMTOOLS,
    samtools_flagstat,
    samtools_index,
    samtools_sort,
    samtools_view_region,
)

READS = [
    # name, flag, contig, position, mapping quality
    ("r3", 0, "chr2", 50, 60),
    ("r1", 0, "chr1", 500, 60),
    ("r2", 0, "chr1", 100, 5),
    ("r5", 512, "chr1", 100, 60),
    ("r4", 4, "*", 0, 0),
]


def test_flagstat_rows() -> None:
    counts = dict.fromkeys(parse.FLAGSTAT_KEYS.values(), 0)
    passed = counts | {"total": 4, "mapped": 3, "mapped %": 75.0}
    report = {"QC-passed reads": passed, "QC-failed reads": counts}
    good, bad = parse.flagstat_rows(json.dumps(report))
    assert (good.qc_passed, good.total, good.mapped) == (True, 4, 3)
    assert (bad.qc_passed, bad.total) == (False, 0)


@pytest.mark.parametrize("value", [None, "3", 1.5, -1])
def test_flagstat_refuses_a_count_that_is_not_one(value: object) -> None:
    counts = dict.fromkeys(parse.FLAGSTAT_KEYS.values(), 0) | {"mapped": value}
    report = {"QC-passed reads": counts, "QC-failed reads": counts}
    with pytest.raises(parse.SamtoolsError, match="mapped"):
        parse.flagstat_rows(json.dumps(report))


@pytest.mark.parametrize(
    "path", ["", "./a.bam", "a/../b.bam", "a//b.bam", "a:b.bam", "-o"]
)
def test_unusual_paths_are_refused(path: str) -> None:
    with pytest.raises(deal.PreContractError):
        samtools_flagstat(path, 1)


@pytest.fixture
def workspace(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """``data/reads.bam``, unsorted, in a directory that is the working directory."""
    if not any(map(shutil.which, runner.CONTAINER_BACKENDS)):
        pytest.skip("no container program is installed")
    monkeypatch.chdir(tmp_path)
    (tmp_path / "data").mkdir()
    (tmp_path / "results").mkdir()
    lines = ["@HD\tVN:1.6", "@SQ\tSN:chr1\tLN:1000", "@SQ\tSN:chr2\tLN:1000"]
    for name, flag, contig, position, quality in READS:
        cigar = "*" if contig == "*" else "4M"
        columns = (name, flag, contig, position, quality, cigar, "*", 0, 0, "ACGT")
        lines.append("\t".join(map(str, (*columns, "IIII"))))
    (tmp_path / "data" / "reads.sam").write_text("\n".join(lines) + "\n")
    command = ["samtools", "view", "-b", "-o"]
    run_tool(SAMTOOLS, [*command, Output("data/reads.bam"), Input("data/reads.sam")])
    return tmp_path


def names(bam: str) -> list[str]:
    """Read names in file order."""
    output = run_tool(SAMTOOLS, ["samtools", "view", Input(bam)])
    return [line.split("\t")[0] for line in output.splitlines()]


@pytest.mark.live
def test_sort_index_view_flagstat(workspace: Path) -> None:
    samtools_sort("data/reads.bam", "results/a.bam", "coordinate", 2)
    assert names("results/a.bam") == ["r2", "r5", "r1", "r3", "r4"]
    samtools_index("results/a.bam", "results/a.bam.bai", 1)

    region = ("results/a.bam", "results/a.bam.bai", "results/r.bam", "chr1")
    samtools_view_region(*region, 1, 200, 0, 1)
    assert names("results/r.bam") == ["r2", "r5"]
    samtools_view_region(*region, 1, 536870912, 20, 1)
    assert names("results/r.bam") == ["r5", "r1"]
    samtools_view_region(*region, 200, 300, 0, 1)
    assert names("results/r.bam") == []

    passed, failed = samtools_flagstat("results/a.bam", 1)
    assert (passed.total, passed.mapped, failed.total) == (4, 3, 1)
    assert sorted(path.name for path in (workspace / "results").iterdir()) == [
        "a.bam",
        "a.bam.bai",
        "r.bam",
    ]


@pytest.mark.live
def test_queryname_sort(workspace: Path) -> None:
    samtools_sort("data/reads.bam", "results/n.bam", "queryname", 1)
    assert names("results/n.bam") == ["r1", "r2", "r3", "r4", "r5"]


@pytest.mark.live
def test_an_unsorted_bam_is_not_indexed(workspace: Path) -> None:
    with pytest.raises(ToolError, match="Unsorted positions"):
        samtools_index("data/reads.bam", "data/reads.bam.bai", 1)
    assert not Path("data/reads.bam.bai").exists()


@pytest.mark.live
def test_a_region_outside_the_bam_raises(workspace: Path) -> None:
    """samtools exits 0 for these and writes an empty BAM."""
    samtools_sort("data/reads.bam", "results/a.bam", "coordinate", 1)
    samtools_index("results/a.bam", "results/a.bam.bai", 1)
    region = ("results/a.bam", "results/a.bam.bai", "results/r.bam")
    with pytest.raises(parse.SamtoolsError, match="no contig '1'"):
        samtools_view_region(*region, "1", 1, 10, 0, 1)
    with pytest.raises(parse.SamtoolsError, match="past the end"):
        samtools_view_region(*region, "chr1", 1001, 1002, 0, 1)
    assert not Path("results/r.bam").exists()
