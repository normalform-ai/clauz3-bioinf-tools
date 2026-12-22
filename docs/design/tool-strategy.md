# Tool strategy for clauz3-bioinf-tools (2026-12-22)

How we choose, cut and build bioinformatics tools for clauz3. This builds on
the survey in `docs/research/biomni-kdense-survey.md`, which covers Biomni,
K-Dense and ToolUniverse.

## What the survey tells us

- **Biomni** gives the agent free-form `exec()` and shell. Its database tools
  send an LLM-written URL straight through. Its CLI wrappers use
  `shell=True`, with arguments pasted into the command string. Clauz3 can
  prove nothing about any of it.
- **K-Dense** is prose skills. Its `retrieval-contract.md`, which says count
  first, stop above 10k records or 100 calls, and treat responses as
  untrusted, is a clauz3 policy written in English. We turn that into
  contracts.
- **ToolUniverse** is the best starting point for remote read-only APIs. It has
  declarative REST specs with path templates, `return_schema` and
  `test_examples`. The specs aren't authoritative, though: only about 8% of
  parameters have enums, and about 2,000 of the 3,000 tools build their URLs
  in Python. So we generate a draft from each spec and then curate it by
  hand.
- None of the three types its files. In all three a "tool" is a function of
  strings, so nothing can check that a pipeline fits together.

## Granularity: one effect per operation

We do wrap CLIs, but we don't make one function per CLI, and we never accept
an argument vector.

| Option | Example | Verdict |
|---|---|---|
| One effect per CLI, free arguments | `samtools(args: list[str])` | No. Clauz3 can't see what the call reads or writes, and a denylist like rsync's refused options is the weakest kind of guarantee. |
| One effect per flag combination | `samtools_view_b_q30_F4(...)` | No. The number of effects explodes and none of them is reused. |
| **One effect per operation** (subcommand × mode) with typed parameters | `samtools_sort(input_bam, output_bam, by: SortKey, threads)` | **Yes.** |

The rules for each effect:

1. **It's a typed function from files to files.** Every input and output path
   is its own scalar parameter, so `@performs` can emit one filesystem
   `Read` or `Write` per path. We reuse stdlib:filesystem's events, so
   policies like "writes only under results/" cover every tool.
2. **Only flags that affect meaning or cost become parameters.** Region,
   quality threshold, sort key and thread count are parameters, with enums
   or bounds wherever we can give them. Output-format flags are fixed by the
   effect's name. Everything else gets a fixed default inside the trusted
   body.
3. **Each effect carries EDAM metadata.** That's the EDAM operation, plus the
   data type and format of each input and output (for example
   `operation_3802` Sorting, `format_2572` BAM). Our event classes follow the
   EDAM operation hierarchy, so subsumption works: a rule about "Alignment"
   covers BWA and minimap2, provided their effects declare Sequence alignment
   as well as Read mapping (EDAM doesn't place Read mapping under Alignment).
   This is the ontology framing the manuscript already uses.
4. **Files have formats and states.** Index requires coordinate-sorted BAM,
   for example. We model "this file is coordinate-sorted" or "this file is
   indexed" as a fluent on the path. Contracts can then say "every output
   BAM is sorted and indexed at the end". Preconditions can't check the
   order of steps yet, because in clauz3 today they see only the call's
   arguments, not fluents.
5. **Results come back as data.** Small results (flagstat, counts,
   summaries) return as `Row`s. Large results stay as files.

Remote APIs keep the NCBI pattern: one effect per endpoint operation, fixed
host, typed arguments, an `ensures` bound on result size, and no URL, raw
query language or SQL/SPARQL/GraphQL text. GraphQL services such as gnomAD
and Open Targets only get fixed, named queries.

## Events shared across libraries

A new `cz3tools/biocore` library holds the event hierarchy that every domain
reuses:

- `ServiceQuery(service, resource)` is a read from a remote service. Each
  domain's own event, such as `EntrezQuery`, becomes a subclass of it. That
  supports policies like "only NCBI and UniProt" or "no remote calls at all".
- `Egress(service, kind)` means user data leaves the machine: a sequence goes
  to BLAST, a variant list to VEP, or a file to hosted inference. It supports
  "no sequence leaves this machine", and links to the minimum cell size and
  release rules in clauz3-tools-datause.
- `Compute(tool, threads)` and `Spend(service, amount)` cover the
  remote-compute and paid tiers.
- EDAM operation classes (`Alignment`, `Sorting`, `VariantCalling`, …) sit
  under the operation events.

## Execution: pinned containers

All local CLI effects go through one runner in biocore:

- It runs a pinned BioContainers image by digest, with Apptainer or Podman,
  or a pixi environment as a fallback.
- Typed input paths are mounted read-only and the output directory
  read-write, with `--network none`. The proof's filesystem events are then
  enforced by the mounts, not just audited.
- The backend is configuration, not an effect argument, so it isn't proved.
  The approval card should still show it; see item 1 of round 2 in
  `docs/clauz3-authoring-feedback.md`.

## Workflows: CWL first

- **Today the clauz3 program is the workflow.** An agent chains typed effects
  in Python, and clauz3 proves bounds over the whole chain, loops included.
- **Later, we import CWL.** CWL is declarative, its `File` inputs carry EDAM
  `format` IRIs, and the community bio-cwl-tools repository publishes CWL
  that runs BioContainers images. A CWL CommandLineTool maps to
  one of our typed effects (drafted by a generator, then curated), and a CWL
  Workflow maps to a clauz3 program. WDL is close behind. Galaxy tool XML
  (the IUC repository) is the largest curated corpus of typed tool
  interfaces, and it's a good source for drafting CLI wrappers, the way
  ToolUniverse is for REST. Snakemake and Nextflow are programs, not
  specifications, so we would only run a whole Snakemake or Nextflow
  workflow from an approved registry, by digest, and treat it as one opaque
  step.
- **Toward Lean.** Each effect is a typed function with a declared file
  footprint and format pre- and postconditions. That's exactly a Lean
  signature: `sort : Bam unsorted → Bam coordSorted` with a footprint
  `{Read in, Write out}`. A workflow is a composition. Three things can be
  proved: that it's well-typed (formats line up), that its footprint is
  contained (it only writes under results/), and, with stronger tool
  specifications, functional properties (sort is a permutation that leaves
  the records unchanged). To keep that door open, biocore exports a
  machine-readable manifest of every effect: EDAM terms, typed ports,
  footprint, pre- and postconditions. The Lean and CWL generators read the
  manifest, not the Python.

## Order of work

1. biocore (events, runner, manifest) plus one complete CLI example:
   samtools sort, index, view by region, and flagstat, with the
   sorted/indexed fluent.
2. Remote read-only wrappers, which are simple and can run in parallel:
   `uniprot`, `ensembl`, `pdb`/`alphafold`, and `ebi` (QuickGO, InterPro,
   ChEMBL). Each moves to the biocore `ServiceQuery` parent once biocore
   lands.
3. `variants` (gnomAD and Open Targets as named GraphQL queries), then
   `clinical` (openFDA and ClinicalTrials.gov).
4. `blast` (remote, with a database enum, a hitlist bound and `Egress` on the
   query) and local CLI domains: `ngs` (bcftools, bwa or minimap2), then
   `phylo` (MAFFT, IQ-TREE).
5. A CWL CommandLineTool → effect generator, run on the bio-cwl-tools
   corpus, then a spike that maps the manifest to Lean.
6. The money tier (hosted inference) last, and never with key, spend or
   delete operations.

## Gaps in clauz3 core this work will hit

- Row fields may be `str`, `int` or `bool` only. E-values, allele
  frequencies and pLDDT need floats (round 2, item 3).
- `@performs` can't take a variable-length list of paths (round 2, item 2).
  The one-path-per-parameter rule above works around it.
- Approval cards have nowhere to show the execution backend (round 2,
  item 1).
- Event fields can't be literals, so the `service` of a `ServiceQuery` or
  `Egress`, the `kind` of an `Egress` and the `tool` of a `Compute` are class
  attributes, and `resource` is left to each service's subclass (round 3,
  item 15).
- Preconditions can't read a fluent, so "index only a sorted BAM" can't be a
  precondition (round 3, item 21).
