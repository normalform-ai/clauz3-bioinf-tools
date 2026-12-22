# clauz3-bioinf-tools

[Clauz3](https://github.com/normalform-ai/clauz3) trusted libraries for
bioinformatics databases and tools. An agent writes a small Python program
against these effects, states guarantees ("only the gene and pubmed databases",
"at most 10 NCBI calls"), and Clauz3 proves them on every branch before
anything runs.

Wrappers are hand-written, using
[ToolUniverse](https://github.com/mims-harvard/ToolUniverse) as the lead for
endpoints and API behavior. Every request is built from a fixed host and typed
arguments; no effect accepts a URL, raw query language or shell command. Lab
robotics and automation are out of scope here.

## Libraries

| Domain | Status | Covers |
|---|---|---|
| [`biocore`](cz3tools/biocore/README.md) | shared | events, cross-library policies such as `only_services`, and the container runner |
| [`ncbi`](cz3tools/ncbi/README.md) | first release | E-utilities: esearch, esummary, efetch, elink |
| [`samtools`](cz3tools/samtools/README.md) | first release | sort, index, view by region and flagstat on local BAM files |
| [`uniprot`](cz3tools/uniprot/README.md) | first release | UniProtKB search, entry by accession, id mapping |
| [`ensembl`](cz3tools/ensembl/README.md) | first release | Ensembl REST: lookup, sequence, region overlap, VEP |
| [`pdb_alphafold`](cz3tools/pdb_alphafold/README.md) | first release | RCSB PDB search and entries; AlphaFold DB models and downloads |
| [`ebi`](cz3tools/ebi/README.md) | first release | QuickGO terms and annotations, InterPro entries and protein matches, ChEMBL molecules, targets and activities |

Planned, in order: `variants`
(gnomAD and Open Targets fixed GraphQL queries), `clinical`, `blast`,
local NGS tools. See [the strategy](docs/design/tool-strategy.md) and
[the survey](docs/research/biomni-kdense-survey.md).

## Install into a project

```bash
clauz3 install /path/to/clauz3-bioinf-tools --into my-project --skills
```

## Example

```python
import clauz3

from cz3tools.ncbi.trusted import contracts as ncbi
from cz3tools.ncbi.trusted.effects import esearch, esummary


class Gene(clauz3.Row):
    uid: str
    name: str
    description: str


@clauz3.guarantee(ncbi.only_databases(["gene"]))
@clauz3.guarantee(ncbi.requests_at_most(2))
def main() -> None:
    ids = esearch("gene", "TP53[sym] AND human[orgn]", 20)
    if ids:
        for gene in esummary(Gene, "gene", list(ids)):
            print(gene.uid, gene.name, gene.description)
```

## Development

Needs [uv](https://docs.astral.sh/uv/) and [just](https://just.systems/). The
`clauz3` dependency points at a local dev checkout (see `pyproject.toml`).

```bash
just test       # ruff, mypy, pytest + doctests, all proof cases
just pytest     # runtime tests with a fake transport (no network)
just cases      # *_pass.py must prove, *_fail.py must not
just live       # smoke tests against the real services and container programs
just manifest   # every effect as JSON, for workflow and Lean generators
```

Feedback on Clauz3 itself, gathered while building these, is in
[docs/clauz3-authoring-feedback.md](docs/clauz3-authoring-feedback.md).
