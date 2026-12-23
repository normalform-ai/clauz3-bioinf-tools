"""Development commands, run from the repository: ``python -m clauz3_bioinf``.

The repository is deliberately not installed as a package. That would put its
``cz3tools`` ahead of the copy ``clauz3 install`` makes in another project.
"""

import json
from pathlib import Path
from typing import Annotated

import typer

from clauz3_bioinf.manifest import build

app = typer.Typer(no_args_is_help=True)


@app.callback()
def main() -> None:
    """Development tools for the clauz3 bioinformatics libraries."""


@app.command()
def manifest(
    root: Annotated[
        Path, typer.Option(help="Directory containing cz3tools/.", exists=True)
    ] = Path("."),
) -> None:
    """Print every trusted effect as JSON: ports, footprint, events and conditions."""
    typer.echo(json.dumps(build(root), indent=2))
