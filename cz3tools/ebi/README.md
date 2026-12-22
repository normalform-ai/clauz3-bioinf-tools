# EBI: QuickGO, InterPro and ChEMBL

Read-only access to three services under `https://www.ebi.ac.uk/`. Each effect
has one fixed path template.

## Effects

| Effect | Resource | Returns | Bounds |
|---|---|---|---|
| `quickgo_terms(ids)` | `quickgo/term` | one `GoTerm` per id, in order | `1 <= len(ids) <= 25`; `len(result) == len(ids)` |
| `quickgo_annotations(accession, aspect, limit)` | `quickgo/annotation` | first `limit` `GoAnnotation` rows | `len(result) <= limit <= 200` |
| `quickgo_annotation_count(accession, aspect)` | `quickgo/annotation` | total annotations | `result >= 0` |
| `interpro_entry(accession)` | `interpro/entry` | one `InterProEntry` | `len(result) == 1` |
| `interpro_protein_matches(accession, limit)` | `interpro/protein` | every `InterProMatch` region | `len(result) <= limit <= 500` |
| `chembl_molecule(chembl_id)` | `chembl/molecule` | one `Molecule` | `len(result) == 1` |
| `chembl_target(chembl_id)` | `chembl/target` | one `Target` | `len(result) == 1` |
| `chembl_activity(activity_id)` | `chembl/activity` | one `Activity` | `len(result) == 1` |
| `chembl_activities(by, chembl_id, standard_type, limit)` | `chembl/activity` | first `limit` `Activity` rows | `len(result) <= limit <= 1000` |
| `chembl_activity_count(by, chembl_id, standard_type)` | `chembl/activity` | total activities | `result >= 0` |

- `accession` is a UniProt accession (`P04637`), except in `interpro_entry`,
  where it is an InterPro entry (`IPR011615`).
- `aspect`: any, biological_process, cellular_component, molecular_function.
- `by`: molecule or target, saying which kind of record `chembl_id` is.
- `standard_type`: any, AC50, CC50, EC50, ED50, GI50, IC50, Kd, Ki, MIC,
  Potency.

Row fields are listed in [`trusted/rows.py`](trusted/rows.py). Decimal
measurements are strings exactly as ChEMBL wrote them (`"41.0"`), because
Clauz3 rows cannot hold floats; a null value is `""`.

**Fail-closed behavior.** An effect raises instead of returning a misleading
result when:

- an id is malformed or duplicated (checked before any request), or a record
  lookup finds nothing;
- a GO id has been merged into another term;
- a returned record is for a different id, aspect or measurement type than
  requested, or lacks an expected field;
- a protein has more than `limit` InterPro regions (no silent truncation), or
  InterPro has no data for it. InterPro gives the same answer for an unknown
  accession and one with no matches.

`quickgo_annotations` and `chembl_activities` return one page. For both, an id
with no data and an unknown id give the same valid empty result.

## Contracts

| Contract | Guarantees |
|---|---|
| `only_services(services)` | only the listed services: `quickgo`, `interpro`, `chembl` |
| `only_resources(resources)` | only the listed resources, named as in the table above |
| `requests_at_most(n)` | at most `n` calls across all EBI effects |
| `service_requests_at_most(service, n)` | at most `n` calls to one service |
| `rows_per_request_at_most(n)` | every call taking `limit` passes `limit <= n` |
| `only_proteins(accessions)` | every QuickGO/InterPro protein query is for a listed accession |
| `no_requests()` / `no_guarantees()` | none / no restriction |

Call budgets count adapter calls. One call makes at most three physical HTTP
requests (one plus two retries on 429/5xx).

Policies that span libraries, such as `only_services(["quickgo", "chembl"])`, are in
[`biocore`](../biocore/README.md). `ebi` imports its events from there, so
the two must be installed together, as `clauz3 install` of this repository does.

## Setup

None; no API key is needed. Throttling (three requests per second) is per
process.

## Writing programs

- Pass every argument explicitly.
- Count first: branch on `quickgo_annotation_count` or `chembl_activity_count`
  before retrieving. EGFR (`CHEMBL203`) has more than 20,000 IC50 activities.
- Check `qualifier` on GO annotations: a `NOT|` prefix negates the annotation.
- Iterate single-record results too: `for target in chembl_target("CHEMBL203"):`.
- A call inside a loop is charged once per possible row, so
  `interpro_protein_matches("P04637", 3)` followed by one call per match
  needs `requests_at_most(4)`.
