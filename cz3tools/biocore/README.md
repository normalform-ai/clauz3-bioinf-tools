# biocore

Events and contracts shared by every library in this repository. Select it
together with any domain library; it has no effects of its own.

## Contracts

| Contract | Guarantees |
|---|---|
| `only_services(services)` | every declared query, egress or charge involves a listed service, e.g. `["ncbi"]` |
| `no_remote_calls()` | no declared query, egress or charge on any service |
| `no_egress()` | no declared user data (sequence, variants, file) is sent out |
| `threads_at_most(count)` | each tool run on this machine uses at most `count` threads |
| `no_guarantees()` | no restriction |

They cover effects that declare a biocore event. Clauz3 refuses a contract
when no selected library performs the event it is about, so `no_egress()`
needs at least one selected library that can send data out.

Search terms and record ids sent by a query are not egress. Use
`no_remote_calls()` to rule those out too.

These effects send user data:

| Effect | `service` | `kind` |
|---|---|---|
| `ensembl`: `vep_hgvs`, `vep_region` | `ensembl` | `variant` |
| `pdb_alphafold`: `pdb_search_sequence` | `rcsb` | `sequence` |

## Service names

| Library | `service` |
|---|---|
| `ncbi` | `ncbi` |
| `uniprot` | `uniprot` |
| `ensembl` | `ensembl` |
| `pdb_alphafold` | `rcsb` and `alphafold` |
| `ebi` | `quickgo`, `interpro` and `chembl` |

## Declaring events in a new library

Subclass the shared event once and name the service there:

```python
from cz3tools.biocore.trusted.events import ServiceQuery


class UniProtQuery(ServiceQuery):
    """Records are read from UniProt."""

    service = "uniprot"
```

Effects then declare `@performs(lambda: UniProtQuery())`.

An effect that sends user data (a sequence, variant, structure or file) must
also perform an `Egress` subclass, or `no_egress()` would wrongly prove:
`@performs(lambda species: [EnsemblQuery(species), VariantEgress()])`.

`service` is a class attribute because Clauz3 event fields must be parameters
of the trusted function. A class that forgets it is refused by
`only_services`.

`ServiceQuery` has no field for what is read, because many effects fix it. Add
a field if the effect takes it as an argument (`db: str` in `EntrezQuery`), or
one subclass per database or endpoint if it doesn't.

Operation events (`Sorting`, `Indexing`, `SequenceAlignment`, ...) follow
[EDAM](https://edamontology.org) and take no fields: `Sorting()`.

## Running command-line tools

Command-line effects run through `trusted/runner.py`, which gives each tool
only the files its effect declares:

- each input file is mounted read-only; nothing else from the host is visible;
- the only writable place is a temporary directory beside the output. When the
  tool succeeds, exactly the declared outputs are moved into place. A failed run
  leaves existing files untouched;
- there is no network, and the image is pinned by digest.

`CLAUZ3_BIOINF_BACKEND` selects how tools run. It is not part of any proof.

| Backend | Isolation | Chosen automatically |
|---|---|---|
| `apptainer`, `podman`, `docker` | mounts, no network | first one found, in this order |
| `pixi` | **none**: the tool runs on your machine, and the file declarations are only trusted | never; set it explicitly |

BioContainers images are `linux/amd64`. The first run downloads the image.

Output directories must already exist. Paths containing `:` or `,` cannot be
mounted and are refused. A symbolic link given as an input is followed, so the
file it points to is what the tool reads.

## Describing a command-line effect

Declare the events on the effect, then record its image and file types in a
call right after it. `BAM` and `BAI` are pairs of EDAM data type and format:

```python
cli_tool(
    samtools_sort,
    image=SAMTOOLS,
    inputs={"input_bam": BAM},
    outputs={"output_bam": BAM},
)
```

`just manifest` prints every effect in the repository as JSON:
parameters, EDAM operations, image, input and output ports, filesystem
footprint, events, conditions, and fluent updates (`state`). Helper functions
used in conditions are defined under `predicates`. It fails if the
ports and the filesystem events disagree, or if an effect declares no events.
Conditions are Python expressions over the parameters and `result`.
