"""Mock BAM effects with a fluent, for the programs in this directory."""

import clauz3
from clauz3.events import Event, performs
from clauz3.fluent import effect, fluent

Sorted = fluent("sorted", key=str, value=bool, initial=False)


class Write(Event):
    path: str


@clauz3.trusted
@effect(lambda output_bam: Sorted.set(output_bam, True))
@performs(lambda output_bam: Write(output_bam))
def sort(input_bam: str, output_bam: str) -> None:
    raise NotImplementedError


@clauz3.requires(lambda bam: Sorted.final[bam] == True)  # noqa: E712
@clauz3.trusted
@performs(lambda bam: Write(bam))
def index(bam: str) -> None:
    raise NotImplementedError


@clauz3.trusted
@performs(lambda path: Write(path))
def overwrite(path: str) -> None:
    raise NotImplementedError
