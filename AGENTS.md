# Writing programs against these libraries

For agents writing Clauz3 programs that use `cz3tools.<domain>.trusted`. For
developing the libraries themselves, see `README.md` and the
`clauz3-authoring` skill.

## General

- Pass every argument explicitly. Defaults are not recorded in effect facts,
  and contracts cannot see them.
- Count first, then fetch. Use `esearch_count` (and later, each domain's
  count effect) before retrieving, and branch on the result.
- State the guarantees the user cares about. Typical NCBI set:
  `only_databases([...])`, `requests_at_most(n)`, `ids_per_request_at_most(n)`.

## Patterns the prover needs

**Copy a returned list before passing it to another effect.** A list returned
by a trusted call cannot be passed directly to another trusted call; copy it
with `list(...)`. Guard against an empty list when the next effect requires
at least one id:

```python
ids = esearch("gene", "TP53[sym] AND human[orgn]", 20)
if ids:
    rows = esummary(Gene, "gene", list(ids))
```

**Prefer one batched call to a loop.** Call budgets over a loop charge the
full length bound of the loop source (`retmax`), so a loop over
`esearch(..., 20)` costs 20 calls against `requests_at_most`. Totals summed
over a loop (`ids_requested_at_most`) are not provable yet.

**Loops cannot accumulate.** No `break`/`continue`/`return`, no appending to
outer lists, no counters in loop bodies over trusted results.

## Policies across libraries

`cz3tools.biocore.trusted.contracts` has `only_services(["ncbi"])`,
`no_remote_calls()` and `no_egress()`, which cover every library here. Select
`biocore` alongside the domain libraries. `no_egress()` is refused when no
selected library can send data out; leave it off in that case.

## NCBI specifics

- `esummary` schemas: field names are esummary document keys, typed `str`,
  `int` or `bool` only. Inspect one record first if unsure which keys exist.
- `elink` raises when a record has more than `retmax` links (TP53 has more
  than 20,000 PubMed links). For heavily linked records, search the target
  database instead, e.g. `esearch("pubmed", "TP53[gene] AND review[pt]", 50)`.
- A search that NCBI silently broadens (an unmatched term, an unknown
  `[field]`) raises. Fix the term rather than catching the error.

## samtools specifics

- Index right after each sort or region extraction; writing a BAM again makes
  its index stale. State `outputs_sorted_and_indexed()` to have this checked.
- Pass `bam + ".bai"` as `output_bai`.
- Use the contig names in the BAM (`chr1` or `1`); a wrong one raises.
- State path limits with `cz3tools.filesystem.trusted.contracts`.
