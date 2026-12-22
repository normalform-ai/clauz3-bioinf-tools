# biocore

Events and contracts shared by every library in this repository. Select it
together with any domain library; it has no effects of its own.

## Contracts

| Contract | Guarantees |
|---|---|
| `only_services(services)` | every declared query, egress or charge involves a listed service, e.g. `["ncbi"]` |
| `no_remote_calls()` | no declared query, egress or charge on any service |
| `no_egress()` | no declared user data (sequence, variants, file) is sent out |
| `no_guarantees()` | no restriction |

They cover effects that declare a biocore event. Clauz3 refuses a contract
when no selected library performs the event it is about, so `no_egress()`
needs at least one selected library that can send data out.

Search terms and record ids sent by a query are not egress. Use
`no_remote_calls()` to rule those out too.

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
`service` is a class attribute because Clauz3 event fields must be parameters
of the trusted function. A class that forgets it is refused by
`only_services`.

`ServiceQuery` has no field for what is read, because many effects fix it. Add
a field if the effect takes it as an argument (`db: str` in `EntrezQuery`), or
one subclass per database or endpoint if it doesn't.

Operation events (`Sorting`, `Indexing`, `SequenceAlignment`, ...) follow
[EDAM](https://edamontology.org) and take no fields: `Sorting()`.
