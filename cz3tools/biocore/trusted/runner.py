"""Run one pinned command-line tool on declared input and output files.

Trusted effects call :func:`run_tool`; it is not an effect itself. An effect
passes its files as :class:`Input` and :class:`Output` arguments, so the runner
knows the whole footprint and enforces it with mounts:

- each input file is mounted read-only, on its own, under ``/in``;
- a private scratch directory is the only writable mount and the working
  directory. After the tool succeeds, exactly the declared outputs are moved to
  their final paths, so other files a tool writes are discarded and a failed
  run leaves no partial output;
- there is no network, and the image is pinned by digest.

``CLAUZ3_BIOINF_BACKEND`` chooses how tools run: ``apptainer``, ``podman``,
``docker`` or ``pixi``. Unset, the first container program found on ``PATH`` is
used, in that order. ``pixi`` runs the tool directly on the host, pinned by
package version and **without isolation**, so it is used only when asked for.
The backend is configuration: no effect takes it and no proof mentions it.
"""

import os
import re
import shutil
import subprocess
import tempfile
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

BACKEND_VARIABLE = "CLAUZ3_BIOINF_BACKEND"
CONTAINER_BACKENDS = ("apptainer", "podman", "docker")
BACKENDS = (*CONTAINER_BACKENDS, "pixi")
#: BioContainers publishes images for this platform only.
PLATFORM = "linux/amd64"
MAX_STDERR = 4000


class ToolError(RuntimeError):
    """The tool failed, or did not produce an output it was asked for."""


@dataclass(frozen=True)
class Image:
    """A BioContainers image pinned by digest, and the Bioconda package in it.

    >>> Image("quay.io/biocontainers/samtools", "latest", "samtools", "1.25")
    Traceback (most recent call last):
    ...
    ValueError: 'latest' is not a sha256 digest
    """

    repository: str
    digest: str
    package: str
    version: str

    def __post_init__(self) -> None:
        if not re.fullmatch(r"sha256:[0-9a-f]{64}", self.digest):
            raise ValueError(f"{self.digest!r} is not a sha256 digest")

    @property
    def reference(self) -> str:
        return f"{self.repository}@{self.digest}"


@dataclass(frozen=True)
class Input:
    """An existing file the tool reads."""

    path: str


@dataclass(frozen=True)
class Output:
    """A file the tool creates or replaces, in an existing directory."""

    path: str


Argument = str | Input | Output


def backend() -> str:
    """The configured backend, or the first container program on ``PATH``."""
    configured = os.environ.get(BACKEND_VARIABLE)
    if configured:
        if configured not in BACKENDS:
            raise ValueError(f"{BACKEND_VARIABLE} must be one of {BACKENDS}")
        return configured
    for name in CONTAINER_BACKENDS:
        if shutil.which(name):
            return name
    raise RuntimeError(
        f"no container program found: install one of {CONTAINER_BACKENDS}, or set "
        f"{BACKEND_VARIABLE}=pixi to run tools on this machine without isolation"
    )


def command(
    name: str, image: Image, arguments: Sequence[Argument], scratch: Path
) -> list[str]:
    """The full command line that runs ``arguments`` with backend ``name``.

    ``scratch`` receives the outputs. Raises if an input is not a file.
    """
    contained = name != "pixi"
    mounts: list[tuple[Path, str]] = []
    argv: list[str] = []
    for argument in arguments:
        if isinstance(argument, Input):
            source = Path(argument.path).resolve(strict=True)
            if not source.is_file():
                raise ValueError(f"input {argument.path!r} is not a file")
            target = f"/in/{len(mounts)}/{Path(argument.path).name}"
            mounts.append((source, target))
            argv.append(target if contained else str(source))
        elif isinstance(argument, Output):
            filename = Path(argument.path).name
            argv.append(f"/out/{filename}" if contained else str(scratch / filename))
        else:
            argv.append(argument)
    if name == "pixi":
        channels = ["--channel", "conda-forge", "--channel", "bioconda"]
        spec = f"{image.package}=={image.version}"
        return ["pixi", "exec", *channels, "--spec", spec, "--", *argv]

    volumes = [
        *(_volume(source, target, "ro") for source, target in mounts),
        _volume(scratch, "/out", "rw"),
    ]
    if name == "apptainer":
        binds = [part for volume in volumes for part in ("--bind", volume)]
        isolation = ["--containall", "--cleanenv", "--net", "--network", "none"]
        return [
            *["apptainer", "exec", *isolation, "--env", "LC_ALL=C", *binds],
            *["--pwd", "/out", f"docker://{image.reference}", *argv],
        ]
    # Both leave outputs owned by the person running Clauz3.
    user = (
        ["--userns", "keep-id", "--security-opt", "label=disable"]
        if name == "podman"
        else ["--user", f"{os.getuid()}:{os.getgid()}"]
    )
    return [
        *[name, "run", "--rm", "--platform", PLATFORM, "--network", "none"],
        *["--read-only", "--cap-drop", "ALL"],
        *["--security-opt", "no-new-privileges", *user, "--env", "LC_ALL=C"],
        *[part for volume in volumes for part in ("--volume", volume)],
        *["--workdir", "/out", image.reference, *argv],
    ]


def _volume(source: Path, target: str, mode: str) -> str:
    """A ``source:target:mode`` mount; the separators cannot be escaped.

    >>> _volume(Path("/data/a.bam"), "/in/0/a.bam", "ro")
    '/data/a.bam:/in/0/a.bam:ro'
    >>> _volume(Path("/data/a:b.bam"), "/in/0/a:b.bam", "ro")
    Traceback (most recent call last):
    ...
    ValueError: '/data/a:b.bam' cannot be mounted: it contains ':' or ','
    """
    if re.search("[:,]", f"{source}{target}"):
        raise ValueError(f"{str(source)!r} cannot be mounted: it contains ':' or ','")
    return f"{source}:{target}:{mode}"


def run_tool(image: Image, arguments: Sequence[Argument]) -> str:
    """Run ``arguments`` in ``image`` and return its standard output.

    Outputs must share one existing directory; an existing output file is
    replaced only if the tool succeeds. Raises :class:`ToolError` when the tool
    exits with an error or does not write a declared output. There is no time
    limit.
    """
    outputs = [Path(a.path) for a in arguments if isinstance(a, Output)]
    directories = {path.parent.resolve(strict=True) for path in outputs}
    if len(directories) > 1:
        raise ValueError("a tool's outputs must share one directory")
    if len({path.name for path in outputs}) < len(outputs):
        raise ValueError("a tool's outputs must be different files")
    # Scratch sits beside the outputs so that moving them is an atomic rename.
    with tempfile.TemporaryDirectory(
        prefix=".clauz3-", dir=next(iter(directories), None)
    ) as directory:
        scratch = Path(directory).resolve()
        completed = subprocess.run(  # noqa: S603
            command(backend(), image, arguments, scratch),
            cwd=scratch,
            env={**os.environ, "LC_ALL": "C"},
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            check=False,
        )
        program = " ".join(a for a in arguments[:2] if isinstance(a, str))
        if completed.returncode != 0:
            raise ToolError(
                f"{program} exited with status {completed.returncode}: "
                f"{completed.stderr[-MAX_STDERR:].strip()}"
            )
        written = [(scratch / path.name, path) for path in outputs]
        for produced, path in written:
            if produced.is_symlink() or not produced.is_file():
                raise ToolError(f"{program} did not write {path.name}")
        for produced, path in written:
            produced.replace(path)
    return completed.stdout
