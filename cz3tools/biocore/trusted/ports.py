"""What a command-line effect's file parameters contain, for the manifest.

Call ``cli_tool`` right after an effect to record its pinned image and the EDAM
data type and format of each file parameter. (It cannot be a decorator: the
prover refuses ones it does not know.) It is metadata: proofs do not read it,
and it changes nothing at run time. ``just manifest`` checks it
against the effect's declared filesystem events and exports both.
"""

import inspect
from collections.abc import Callable, Mapping
from dataclasses import dataclass

from cz3tools.biocore.trusted.events import EDAM
from cz3tools.biocore.trusted.runner import Image

#: The attribute ``cli_tool`` sets on a trusted function.
TOOL_ATTRIBUTE = "__clauz3_bioinf_tool__"


@dataclass(frozen=True)
class Port:
    """The EDAM data type and format of a file."""

    data: str
    format: str


#: Nucleic acid sequence alignment (data_1383) in BAM (format_2572).
BAM = Port(EDAM + "data_1383", EDAM + "format_2572")
#: Data index (data_0955) in BAI (format_3327).
BAI = Port(EDAM + "data_0955", EDAM + "format_3327")


@dataclass(frozen=True)
class CliTool:
    """A command-line effect's image and file ports, by parameter name."""

    image: Image
    inputs: Mapping[str, Port]
    outputs: Mapping[str, Port]


def cli_tool(
    function: Callable[..., object],
    *,
    image: Image,
    inputs: Mapping[str, Port],
    outputs: Mapping[str, Port],
) -> None:
    """Record the image and file ports of a trusted function.

    >>> def count(path: str) -> int: ...
    >>> image = Image("quay.io/x/y", "sha256:" + "0" * 64, "y", "1")
    >>> cli_tool(count, image=image, inputs={"bam": BAM}, outputs={})
    Traceback (most recent call last):
    ...
    ValueError: count has no parameter ['bam']
    """
    unknown = sorted({*inputs, *outputs} - set(inspect.signature(function).parameters))
    if unknown:
        raise ValueError(f"{function.__name__} has no parameter {unknown}")
    setattr(function, TOOL_ATTRIBUTE, CliTool(image, dict(inputs), dict(outputs)))
