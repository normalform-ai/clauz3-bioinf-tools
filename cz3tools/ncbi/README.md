# NCBI E-utilities

Read-only Entrez access over `https://eutils.ncbi.nlm.nih.gov/entrez/eutils/`.

## Effects

| Effect | Returns | Bounds |
|---|---|---|
| `esearch(db, term, retmax)` | first `retmax` UIDs (NCBI's sort order) | `1 <= retmax <= 500`; `len(result) <= retmax` |
| `esearch_count(db, term)` | total matches | `result >= 0` |
| `esummary(schema, db, ids)` | one `schema` row per id, in order | `1 <= len(ids) <= 200`; `len(result) == len(ids)` |
| `efetch(db, ids, rettype, retmode)` | full records as text | `1 <= len(ids) <= 200`; 20 MB response cap |
| `elink(dbfrom, db, linkname, uid, retmax)` | linked UIDs | `len(result) <= retmax <= 1000` |

`db` must be one of: assembly, bioproject, biosample, clinvar, gds, gene,
medgen, mesh, nuccore, pmc, protein, pubmed, snp, sra, structure, taxonomy.

**Fail-closed behavior.** An effect raises instead of returning a misleading
result when:

- NCBI drops or ignores part of a search term and answers a broader query;
- an id is malformed, duplicated or unknown to NCBI;
- a summary record lacks a requested field, or a field has the wrong type;
- elink would return more than `retmax` links (no silent truncation).

A search with zero hits is a valid empty result.

## Contracts

| Contract | Guarantees |
|---|---|
| `only_databases(dbs)` | every database read is listed (both sides of `elink`) |
| `requests_at_most(n)` | at most `n` calls across all NCBI effects |
| `searches_at_most(n)` | at most `n` `esearch` + `esearch_count` calls |
| `search_page_at_most(n)` | every `esearch` passes `retmax <= n` |
| `ids_per_request_at_most(n)` | every `esummary`/`efetch` sends at most `n` ids |
| `ids_requested_at_most(n)` | total ids across `esummary`/`efetch` (not provable through loops yet) |
| `only_terms(terms)` | every search term is exactly one of `terms` |
| `no_term_contains(s)` | no search term contains literal `s` |
| `no_requests()` / `no_guarantees()` | none / no restriction |

Call budgets count adapter calls. One call makes at most three physical HTTP
requests (one plus two retries on 429/5xx).

Policies that span libraries, such as `only_services(["ncbi"])`, are in
[`biocore`](../biocore/README.md). `ncbi` imports its events from there, so the
two must be installed together, as `clauz3 install` of this repository does.

## Setup

Optional: export `NCBI_API_KEY` (raises the limit from 3 to 10 requests per
second) and `NCBI_EMAIL`. Throttling is per process.

## Writing programs

- Pass every argument explicitly; defaults are invisible to contracts.
- Count first: branch on `esearch_count` before retrieving.
- Copy a returned id list with `list(...)` before passing it to another
  effect, and guard against an empty list:
  `ids = esearch(...)`, then `if ids: esummary(Gene, "gene", list(ids))`.
- Prefer one batched `esummary`/`efetch` over a loop: call budgets over a
  loop charge the loop source's full `retmax`.
- `elink` refuses records with more than `retmax` links (TP53 has more than
  20,000 PubMed links); search the target database instead.
- A search NCBI silently broadens raises; fix the term rather than catching it.
