# UniProt

Read-only UniProt access over `https://rest.uniprot.org/`. No API key needed.

## Effects

| Effect | Returns | Bounds |
|---|---|---|
| `search_count(field, value, organism_id, reviewed)` | total matching entries | `result >= 0` |
| `search(schema, field, value, organism_id, reviewed, size)` | first `size` entries (UniProt's relevance order) | `1 <= size <= 500`; `len(result) <= size` |
| `get_entry(schema, accession)` | the entry, as a one-row list | `len(result) == 1` |
| `map_ids(source, target, ids, taxon_id, max_results)` | `IdMapping(source_id, target_id, mapped)` rows | `1 <= len(ids) <= 100`; `len(result) <= max_results <= 500` |

- `field`: `gene_exact`, `gene`, `protein_name`, `ec` (four parts, such as
  `2.7.11.1`) or `go` (a GO id). `value` is one phrase, never query syntax.
- `organism_id`: exact NCBI taxon id, or `0` for any.
- `reviewed`: `reviewed` (Swiss-Prot), `unreviewed` (TrEMBL) or `any`.
- `source`/`target`: `UniProtKB_AC-ID` to an external type, or an external type
  to `UniProtKB` or `UniProtKB-Swiss-Prot`. External types: ChEMBL, Ensembl,
  Ensembl_Protein, Ensembl_Transcript, FlyBase, GeneID, Gene_Name, HGNC, KEGG,
  MGI, OMA, PDB, PomBase, RGD, RefSeq_Nucleotide, RefSeq_Protein, Reactome,
  SGD, STRING, UniParc, WormBase, ZFIN.
- `taxon_id`: restricts `Gene_Name` lookups to one organism; `0` otherwise.

`schema` is a `clauz3.Row` using any of these fields:

| Type | Fields |
|---|---|
| `str` | `accession`, `entry_name`, `protein_name`, `gene_name`, `organism_name`, `function`, `sequence` |
| `int` | `organism_id`, `length` |
| `bool` | `reviewed` |

`protein_name`, `gene_name` and `function` are empty when the entry has none.

**Fail-closed behavior.** An effect raises instead of returning a misleading
result when:

- a search value contains a quote, backslash or wildcard, or is not a valid EC
  number or GO id for that field;
- a search returns an entry from another organism or review status;
- an accession is malformed, unknown, deleted or merged into another entry;
- a mapping has more than `max_results` rows (no silent truncation), fails, or
  does not finish in about a minute.

A search with zero hits is a valid empty result. An id without a mapping comes
back as a row with `mapped` false.

## Contracts

| Contract | Guarantees |
|---|---|
| `requests_at_most(n)` | at most `n` calls across all UniProt effects |
| `entries_at_most(n)` | at most `n` entries fetched with `get_entry` |
| `search_results_at_most(n)` | `size` summed over all searches is at most `n` |
| `only_accessions(accessions)` | every entry read is listed; no `search` |
| `only_organisms(ids)` | every search names a listed taxon id |
| `only_reviewed_searches()` | every search asks for reviewed entries |
| `mapped_ids_per_request_at_most(n)` | every `map_ids` sends at most `n` ids |
| `no_value_contains(s)` | no search value contains literal `s` |
| `no_requests()` / `no_guarantees()` | none / no restriction |

Call budgets count adapter calls. One call makes at most three physical HTTP
requests, except `map_ids`, which also polls its job.

Policies that span libraries, such as `only_services(["uniprot"])`, are in
[`biocore`](../biocore/README.md). `uniprot` imports its events from there, so
the two must be installed together, as `clauz3 install` of this repository does.

## Writing programs

- Pass every argument explicitly; defaults are invisible to contracts.
- Count first: branch on `search_count` before searching.
- `search` already returns the fields you need; do not follow it with
  `get_entry` for each hit.
- Read a single entry with a loop, `for entry in get_entry(...)`, or index it,
  `get_entry(...)[0]`; `[entry] = ...` is not supported by the prover.
- Check `mapped` before using `target_id`.
