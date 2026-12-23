"""Mock command-line effects, for tests of the runner's metadata and manifest."""

import clauz3
from clauz3.events import performs
from clauz3.fluent import effect, fluent
from cz3tools.filesystem.trusted.events import Read, Write

from cz3tools.biocore.trusted.events import Compute, Sorting
from cz3tools.biocore.trusted.ports import BAM, cli_tool
from cz3tools.biocore.trusted.runner import Image

DEMO = Image("quay.io/biocontainers/demo", "sha256:" + "0" * 64, "demo", "1.0")

DemoOrder = fluent("demo_order", key=str, value=str, initial="untouched")


class DemoCompute(Compute):
    tool = "demo"


@clauz3.requires(lambda input_bam, output_bam, by, threads: input_bam != output_bam)
@clauz3.requires(
    lambda input_bam, output_bam, by, threads: 1 <= threads and threads <= 4,
    message="threads must be 1-4",
)
@clauz3.ensures(lambda result: result >= 0)
@clauz3.trusted
@effect(lambda output_bam, by: DemoOrder.set(output_bam, by))
@performs(
    lambda input_bam, output_bam, threads: [
        Read(input_bam),
        Write(output_bam),
        DemoCompute(threads),
        Sorting(),
    ]
)
def demo_sort(input_bam: str, output_bam: str, by: str, threads: int) -> int:
    """Sort a file and return its record count."""
    raise NotImplementedError


cli_tool(
    demo_sort,
    image=DEMO,
    inputs={"input_bam": BAM},
    outputs={"output_bam": BAM},
)


@clauz3.trusted
@performs(lambda input_bam: Read(input_bam))
def undeclared_write(input_bam: str, output_bam: str) -> None:
    """Has an output port but declares no write; the manifest must refuse it."""
    raise NotImplementedError


cli_tool(
    undeclared_write,
    image=DEMO,
    inputs={"input_bam": BAM},
    outputs={"output_bam": BAM},
)


# fmt: off
@clauz3.requires(lambda count: count > 0, message="count must be > 0, (one line)")
@clauz3.ensures(lambda count, result: result <= count, message="at most count")
@clauz3.trusted
@performs(lambda count: DemoCompute(count))
def one_line_contracts(count: int) -> int:
    """Has each contract, message included, on a single line."""
    raise NotImplementedError
# fmt: on
