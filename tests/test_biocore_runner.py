"""The runner: command lines per backend, and what happens to a tool's files."""

from __future__ import annotations

import shutil
from pathlib import Path

import pytest

from cz3tools.biocore.trusted import runner
from cz3tools.biocore.trusted.runner import (
    Argument,
    Image,
    Input,
    Output,
    ToolError,
    run_tool,
)

SAMTOOLS = Image(
    repository="quay.io/biocontainers/samtools",
    digest="sha256:d9652375d1cccafca56738b2c7c4fe6c5234dd798af3c3874f96f5f49f92c8a1",
    package="samtools",
    version="1.25",
)
SAM = "@HD\tVN:1.6\n@SQ\tSN:chr1\tLN:100\nr1\t0\tchr1\t5\t60\t4M\t*\t0\t0\tACGT\tIIII\n"


@pytest.fixture
def sam(tmp_path: Path) -> Path:
    path = tmp_path / "data" / "reads.sam"
    path.parent.mkdir()
    path.write_text(SAM)
    return path


@pytest.fixture
def results(tmp_path: Path) -> Path:
    path = tmp_path / "results"
    path.mkdir()
    return path


@pytest.fixture
def fake_docker(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """A ``docker`` that runs ``$FAKE_TOOL`` in the scratch directory."""
    program = tmp_path / "bin" / "docker"
    program.parent.mkdir()
    program.write_text(
        '#!/bin/sh\nprintf "%s\\n" "$@" > "$0.args"\neval "$FAKE_TOOL"\n'
    )
    program.chmod(0o755)
    monkeypatch.setenv("PATH", f"{program.parent}:/usr/bin:/bin")
    monkeypatch.setenv(runner.BACKEND_VARIABLE, "docker")
    return program


@pytest.mark.parametrize("name", runner.CONTAINER_BACKENDS)
def test_container_mounts_are_the_whole_footprint(
    name: str, sam: Path, results: Path
) -> None:
    arguments: list[Argument] = [
        "tool",
        "-o",
        Output("results/out.bam"),
        Input(str(sam)),
    ]
    line = runner.command(name, SAMTOOLS, arguments, results)
    flag = "--bind" if name == "apptainer" else "--volume"
    mounts = [value for key, value in zip(line, line[1:], strict=False) if key == flag]
    assert mounts == [
        f"{sam.resolve()}:/in/0/reads.sam:ro",
        f"{results}:/out:rw",
    ]
    assert line[line.index("--network") + 1] == "none"
    assert line[-4:] == ["tool", "-o", "/out/out.bam", "/in/0/reads.sam"]
    assert line[-5].endswith(SAMTOOLS.reference)


def test_pixi_uses_host_paths_and_the_pinned_version(sam: Path, results: Path) -> None:
    arguments: list[Argument] = ["tool", Output("results/out.bam"), Input(str(sam))]
    line = runner.command("pixi", SAMTOOLS, arguments, results)
    assert line[line.index("--spec") + 1] == "samtools==1.25"
    assert line[-3:] == ["tool", str(results / "out.bam"), str(sam.resolve())]


def test_only_declared_outputs_are_kept(
    fake_docker: Path, results: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("FAKE_TOOL", "echo new > out.bam; echo x > extra; echo said")
    (results / "out.bam").write_text("old")
    assert run_tool(SAMTOOLS, ["t", Output(str(results / "out.bam"))]) == "said\n"
    assert [path.name for path in results.iterdir()] == ["out.bam"]
    assert (results / "out.bam").read_text() == "new\n"


@pytest.mark.parametrize(
    ("tool", "message"),
    [
        ("echo partial > out.bam; echo broken >&2; exit 3", "status 3: broken"),
        ("true", "did not write out.bam"),
        ("ln -s /etc/hosts out.bam", "did not write out.bam"),
    ],
)
def test_failure_leaves_the_old_output(
    tool: str,
    message: str,
    fake_docker: Path,
    results: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("FAKE_TOOL", tool)
    (results / "out.bam").write_text("old")
    with pytest.raises(ToolError, match=message):
        run_tool(SAMTOOLS, ["t", Output(str(results / "out.bam"))])
    assert [path.name for path in results.iterdir()] == ["out.bam"]
    assert (results / "out.bam").read_text() == "old"


def test_bad_files_are_refused_before_running(
    fake_docker: Path, sam: Path, results: Path
) -> None:
    with pytest.raises(FileNotFoundError):
        run_tool(SAMTOOLS, ["t", Input(str(sam.parent / "missing"))])
    with pytest.raises(ValueError, match="is not a file"):
        run_tool(SAMTOOLS, ["t", Input(str(sam.parent))])
    with pytest.raises(FileNotFoundError):
        run_tool(SAMTOOLS, ["t", Output(str(results / "missing" / "out"))])
    with pytest.raises(ValueError, match="share one directory"):
        run_tool(
            SAMTOOLS, ["t", Output(str(results / "a")), Output(str(sam.parent / "b"))]
        )
    with pytest.raises(ValueError, match="different files"):
        run_tool(SAMTOOLS, ["t", *[Output(str(results / "a"))] * 2])
    assert not fake_docker.with_name("docker.args").exists()


def test_backend_choice(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Pixi has no isolation, so it is never picked without being asked for."""
    for name in ("docker", "podman", "pixi"):
        (tmp_path / name).touch(mode=0o755)
    monkeypatch.setenv("PATH", str(tmp_path))
    monkeypatch.delenv(runner.BACKEND_VARIABLE, raising=False)
    assert runner.backend() == "podman"
    (tmp_path / "podman").unlink()
    (tmp_path / "docker").unlink()
    with pytest.raises(RuntimeError, match="without isolation"):
        runner.backend()
    monkeypatch.setenv(runner.BACKEND_VARIABLE, "pixi")
    assert runner.backend() == "pixi"
    monkeypatch.setenv(runner.BACKEND_VARIABLE, "host")
    with pytest.raises(ValueError, match="must be one of"):
        runner.backend()


@pytest.fixture(params=runner.BACKENDS)
def live_backend(
    request: pytest.FixtureRequest, monkeypatch: pytest.MonkeyPatch
) -> str:
    name: str = request.param
    if shutil.which(name) is None:
        pytest.skip(f"{name} is not installed")
    monkeypatch.setenv(runner.BACKEND_VARIABLE, name)
    return name


@pytest.mark.live
def test_real_tool(live_backend: str, sam: Path, results: Path) -> None:
    bam = results / "out.bam"
    run_tool(
        SAMTOOLS, ["samtools", "view", "-b", "-o", Output(str(bam)), Input(str(sam))]
    )
    assert [path.name for path in results.iterdir()] == ["out.bam"]
    assert run_tool(SAMTOOLS, ["samtools", "view", "-c", Input(str(bam))]) == "1\n"


@pytest.mark.live
def test_containers_are_isolated(live_backend: str, sam: Path, results: Path) -> None:
    if live_backend == "pixi":
        pytest.skip("pixi runs on the host")
    script = "ls /sys/class/net; echo x >> $0 && echo wrote; touch /etc/x && echo wrote"
    said = run_tool(SAMTOOLS, ["sh", "-c", script + "; true", Input(str(sam))])
    assert "eth0" not in said
    assert "wrote" not in said
    assert sam.read_text() == SAM
