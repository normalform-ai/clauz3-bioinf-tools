# RCSB PDB and AlphaFold DB

Read-only access to `https://search.rcsb.org/`, `https://data.rcsb.org/` and
`https://alphafold.ebi.ac.uk/`. No API key is needed.

## Effects

| Effect | Returns | Bounds |
|---|---|---|
| `pdb_search_count(text)` | total entries matching every word | `result >= 0` |
| `pdb_search_text(text, max_results)` | entry ids, best first | `len(result) <= max_results <= 100` |
| `pdb_search_uniprot(accession, max_results)` | ids of entries containing the protein | `len(result) <= max_results <= 100` |
| `pdb_search_sequence(sequence, min_identity_percent, max_results)` | polymer entity ids (`4HHB_1`) | 10-5000 residues; `len(result) <= max_results <= 100` |
| `pdb_entry(pdb_id)` | `PdbEntry` | `len(result) == 1` |
| `pdb_polymer_entity(entity_id)` | `PolymerEntity` | `len(result) == 1` |
| `alphafold_models(accession, max_models)` | `AlphaFoldModel` per model | `len(result) <= max_models <= 100` |
| `alphafold_download(model_id, version, file_type, path)` | bytes written | one file, at most 100 MB |

`file_type` is `cif`, `bcif`, `pdb`, `plddt` (per-residue confidence, JSON) or
`pae` (predicted aligned error, JSON).

Row fields:

- `PdbEntry`: `pdb_id`, `title`, `methods`, `resolution_mA` (thousandths of an
  angstrom, 0 if none), `release_date`, `polymer_entity_count`
- `PolymerEntity`: `entity_id`, `description`, `polymer_type`, `sequence`,
  `sequence_length`, `chains`, `uniprot_accessions`, `organisms`
- `AlphaFoldModel`: `model_id`, `version`, `uniprot_accession`, `gene`,
  `organism`, `sequence_start`, `sequence_end`, `mean_plddt_x100`

**Fail-closed behavior.** An effect raises instead of returning a misleading
result when an id is malformed or unknown, a service reports an error, a record
lacks a field, an accession has more than `max_models` models, or a download is
missing, empty or incomplete (nothing is written). HTTP redirects are refused.
A search with zero hits is a valid empty result; searches return one page, not
necessarily every match, and cover experimental structures only.

Search text is plain words, all of which must match. RCSB's query operators
(`"`, `|`, `*`, `+` and a leading `-`) are refused; `beta-lactamase` is fine.

**Egress:** `pdb_search_sequence` sends the sequence to RCSB and performs an
`Egress` event, so biocore's `no_egress()` rules it out. Search text, ids and
accessions are not egress.

## Contracts

| Contract | Guarantees |
|---|---|
| `requests_at_most(n)` | at most `n` calls across all effects, downloads included |
| `downloads_at_most(n)` / `no_downloads()` | at most `n` / no files downloaded |
| `search_page_at_most(n)` | every id-returning search passes `max_results <= n` |
| `only_queries(values)` | everything sent (id, accession, sequence, text) is listed |
| `no_query_contains(s)` | nothing sent contains literal `s` |
| `no_rcsb_requests()` / `no_alphafold_requests()` | that service is not contacted |
| `no_requests()` / `no_guarantees()` | none / no restriction |

`alphafold_download` performs the stdlib filesystem `Write` event, so
filesystem contracts say where files may go:

```python
import clauz3
from cz3tools.filesystem.trusted import contracts as fs

from cz3tools.pdb_alphafold.trusted import contracts as structures
from cz3tools.pdb_alphafold.trusted.effects import alphafold_download, alphafold_models


@clauz3.guarantee(fs.only_writes_files_under(clauz3.DirectoryPath("results")))
@clauz3.guarantee(structures.downloads_at_most(1))
def main() -> None:
    for model in alphafold_models("P69905", 1):
        alphafold_download(model.model_id, model.version, "cif", "results/hba.cif")
```

Call budgets count adapter calls. One call makes at most three physical HTTP
requests (one plus two retries on 429/5xx), spaced 0.1 s apart per process.

Policies that span libraries, such as `only_services(["rcsb", "alphafold"])`, are in
[`biocore`](../biocore/README.md). `pdb_alphafold` imports its events from there, so
the two must be installed together, as `clauz3 install` of this repository does.

## Writing programs

- Pass every argument explicitly.
- Effects that describe one record return a one-row list; loop over it.
- `alphafold_models` includes isoforms (TP53 has nine models); allow for them
  in `max_models`.
- Prefer literal download paths. To build a path from a returned id, guard the
  whole path first, or its safety cannot be proved:

  ```python
  path = "results/" + model.model_id + ".cif"
  if ".." not in path and "//" not in path and "/." not in path:
      if "\\" not in path:
          alphafold_download(model.model_id, model.version, "cif", path)
  ```

- A download replaces an existing file and creates missing parent directories.
