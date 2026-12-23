# Ensembl REST

Read-only access to `https://rest.ensembl.org/`. No API key is needed.

## Effects

| Effect | Returns | Bounds |
|---|---|---|
| `lookup_id(schema, species, stable_id)` | the gene, transcript, exon or protein | `len(result) == 1` |
| `lookup_symbol(schema, species, symbol)` | the gene | `len(result) == 1` |
| `sequence_id(species, stable_id, seq_type, max_length)` | sequence letters | `len(result) <= max_length <= 5,000,000` |
| `sequence_region(species, chromosome, start, end, strand)` | DNA letters | `len(result) == end - start + 1 <= 1,000,000` |
| `overlap_region(schema, species, chromosome, start, end, feature, max_results)` | overlapping features | region up to 5,000,000; `len(result) <= max_results <= 5000` |
| `vep_hgvs(schema, species, hgvs, max_results)` | one row per transcript consequence | `len(result) <= max_results <= 5000` |
| `vep_region(schema, species, chromosome, start, end, allele, max_results)` | one row per transcript consequence | region up to 10,000; `len(result) <= max_results <= 5000` |

**Egress:** `vep_hgvs` and `vep_region` send the variant to Ensembl. A variant
from a person can be identifying; `no_variants_sent()` proves none is sent.
Both effects perform an `Egress` event, so biocore's `no_egress()` rules them out
too. Ids, symbols and region coordinates are not egress.

- `species`: homo_sapiens, mus_musculus, rattus_norvegicus, danio_rerio,
  drosophila_melanogaster, caenorhabditis_elegans, saccharomyces_cerevisiae,
  gallus_gallus, sus_scrofa, bos_taurus, canis_lupus_familiaris,
  macaca_mulatta, pan_troglodytes, xenopus_tropicalis. Aliases such as `human`
  are refused.
- `seq_type`: genomic, cdna, cds, protein (gene ids support only genomic).
- `feature`: gene, transcript, exon, cds, repeat, regulatory, variation.
- Coordinates are 1-based and inclusive, on Ensembl's current assembly (GRCh38
  for human). Chromosomes are named `17`, not `chr17`.

**Fail-closed behavior.** An effect raises instead of returning a misleading
result when an argument is malformed, an id or symbol is unknown or belongs to
another species, a sequence region runs past the end of a chromosome (Ensembl
silently clips it), a result is larger than `max_length` or `max_results`, or a
record lacks a requested field. A region with no features is a valid empty
result.

## Row fields

Schema field names are Ensembl JSON keys, typed `str`, `int` or `bool`:

- lookup: `id`, `display_name`, `description`, `biotype`, `seq_region_name`,
  `start`, `end`, `strand`, `assembly_name`, `canonical_transcript` (genes)
- overlap: `id`, `feature_type`, `start`, `end`, `strand`, `biotype`,
  `external_name`; variations have `consequence_type`, `alleles`,
  `clinical_significance`; repeats have `description` and no `id`
- VEP: `gene_symbol`, `gene_id`, `transcript_id`, `biotype`, `impact`,
  `consequence_terms`, `variant_allele`, `amino_acids`, `protein_start`,
  `sift_score`, `polyphen_prediction`; repeated on every row:
  `most_severe_consequence`, `allele_string`, `seq_region_name`

Lists are comma-joined and decimal scores are text. Ensembl omits keys that do
not apply (`amino_acids` for an intron variant, `display_name` for an unnamed
gene): declare those `str` and test for `""`. An `int` field that is absent
raises, so declare VEP positions such as `protein_start` as `str`.

VEP rows cover transcript and intergenic consequences. Regulatory consequences
are not returned, although `most_severe_consequence` takes them into account.

## Contracts

| Contract | Guarantees |
|---|---|
| `only_species(species)` | every call names a listed species |
| `requests_at_most(n)` | at most `n` calls across all Ensembl effects |
| `region_length_at_most(n)` | every sequence, overlap and VEP region spans at most `n` bases |
| `id_sequence_length_at_most(n)` | every `sequence_id` passes `max_length <= n` |
| `variants_sent_at_most(n)` / `no_variants_sent()` | at most `n` / no VEP calls |
| `no_requests()` / `no_guarantees()` | none / no restriction |

Call budgets count adapter calls. One call makes at most three physical HTTP
requests (one plus two retries on 429/5xx). Throttling is per process.

Policies that span libraries, such as `only_services(["ensembl"])`, are in
[`biocore`](../biocore/README.md). `ensembl` imports its events from there, so
the two must be installed together, as `clauz3 install` of this repository does.

## Writing programs

- Pass every argument explicitly; defaults are invisible to contracts.
- Lookups return a one-row list; loop over it. The loop counts once.
- Coordinates from a lookup are unconstrained to the prover. Guard them before
  a region call:

  ```python
  for gene in lookup_symbol(Gene, "homo_sapiens", "TP53"):
      if 1 <= gene.start and gene.start <= gene.end:
          if gene.end - gene.start < 100000:
              print(sequence_region("homo_sapiens", "17", gene.start, gene.end, 1))
  ```

- A well-studied gene can have 100 or more transcripts, so allow for that in
  `max_results` for VEP.
