# Survey: Biomni and K-Dense scientific skills (2026-10-17)

Sources: shallow clones of `snap-stanford/Biomni` and
`K-Dense-AI/claude-scientific-skills` taken on 2026-10-17.

## Biomni

- Tools are plain functions in `biomni/tool/<category>.py`, each with a matching
  hand-written schema dict in `tool_description/<category>.py`. There are 22
  categories and about 227 functions. The registry (`tool_registry.py`) records
  no side-effect metadata.
- The agent runs free-form Python, R or Bash through `exec()` and subprocess
  (`agent/a1.py:1124`, `tool/support_tools.py:13`). Nothing limits what that
  code can do.
- `database.py` covers about 40 remote APIs. Most `query_*` functions take a
  natural-language prompt, send it to an LLM together with a pickled API schema
  (`schema_db/*.pkl`), and fetch whatever `full_url` the LLM returns. When the
  `endpoint` argument is a full URL, it is used verbatim (for example
  `query_uniprot`, lines 448-541). This is exactly the pattern clauz3 should
  replace: URLs built from fixed host and path templates plus typed arguments.
- Hosts include rest.uniprot.org, eutils.ncbi.nlm.nih.gov, rest.ensembl.org,
  rcsb.org, alphafold.ebi.ac.uk, www.ebi.ac.uk (InterPro, QuickGO, ChEMBL,
  GWAS), rest.kegg.jp, string-db.org, reactome.org, gnomAD and Open Targets
  (GraphQL), Monarch, openFDA, ClinicalTrials.gov, ENCODE, JASPAR and others.
- `blast_sequence` submits to the remote NCBI BLAST queue with `NCBIWWW.qblast`.
- Downloads from AlphaFold, PDB, STRING and Reactome write to unconstrained
  paths.
- Several CLI wrappers (GATK, samtools, bwa, MACS2, HOMER, IQ-TREE, Prokka,
  DiffDock via docker) use `shell=True`, and some interpolate arguments into the
  command string (`genetics.py:1583`, `cancer_biology.py:520`).
- Some tools install software at runtime: conda, `pip install`, `git clone` of
  a 25 GB model, `docker pull`.
- The data lake is about 200 parquet/csv/pkl files downloaded once from S3.
  After that it is read locally.

## K-Dense claude-scientific-skills (177 skills)

- These are prose skills: `SKILL.md`, plus optional `references/` and
  `scripts/`. Nothing about them is enforced.
- `database-lookup` has reference files for 80 databases. Its
  `references/retrieval-contract.md` is close to a clauz3 policy written in
  prose: count first, stop above 10k records or 100 calls, and treat responses
  as untrusted.
- The skills with real risk are:
  - Money: fictiv, ginkgo-cloud-lab, adaptyv, dnanexus, latch, modal, tamarind,
    rowan.
  - Physical action: opentrons and pylabrobot.
  - External writes: benchling, labarchive, omero, datalad, pyzotero.

## Overlap between the two

Both cover UniProt, NCBI E-utilities, Ensembl/UCSC, PDB/AlphaFold, KEGG,
Reactome, STRING, QuickGO, InterPro, gnomAD, GWAS Catalog, Open Targets,
ChEMBL, PubChem, remote BLAST, samtools/MACS2/IQ-TREE, and lab-automation
simulation.

## Candidate clauz3 domains

| Tier | Domain | Effects | Example guarantees |
|---|---|---|---|
| Read-only remote | `ncbi` (E-utilities) | esearch, esummary, efetch | only these dbs; at most N calls; at most N ids per call |
| | `uniprot` | search, get_entry, idmapping | at most K entries; only listed accessions |
| | `ensembl` | lookup, sequence, overlap, vep | species allowlist; region length at most L |
| | `pdb` / `alphafold` | search, entry, download | downloads only under ./results; at most N downloads |
| | `ebi` (InterPro, QuickGO, ChEMBL) | typed endpoints | path-prefix allowlist |
| | `variants` (gnomAD, Open Targets) | fixed named GraphQL queries | only approved queries |
| Remote compute | `blast` (NCBI) | submit, poll, fetch | at most N submissions; db allowlist; query length at most L |
| Local CLI | `ngs` (samtools, bcftools) | view, index, filter | reads only data/; writes only results/; no network |
| | `phylo` (MAFFT, IQ-TREE) | align, tree | bootstrap count at most N |
| Real-world | `opentrons` | simulate, upload, run | simulate only; at most one run on robot X |
| | `benchling` | reads, create, register | read-only; or at most 20 creates in folder F |
| | cloud workflows / orders | quote, submit | at most one order; total at most $X |

Notes for clauz3 modeling:

- Rate limits (for example NCBI's 3 requests/s) are wall-time properties that
  the prover cannot express. They belong in the effect body as throttling, not
  in contracts. Contracts can bound call counts and per-call result sizes
  instead, using `@clauz3.ensures(len(result) <= N)`.
- API keys come from configuration (`requirements.setup`). They are never
  effect arguments.

## ToolUniverse (mims-harvard/ToolUniverse, HEAD 9f6b139, 2026-10-18)

- About 3,028 JSON tool specs in `src/tooluniverse/data/*.json`. Each spec's
  `type` names a Python class (729 types). Every spec has a JSON Schema
  `parameter`, a `return_schema` and `test_examples`.
- **Declarative REST format.** In `base_rest_tool.py`, `fields.endpoint` holds a
  path template, filled from arguments with `quote()`. The remaining arguments
  become query params (renamed via `param_mapping`). About 250 tools are pure
  `BaseRESTTool` GETs, and 1,008 carry an endpoint. GraphQL tools (OpenTargets
  76, gnomAD 9) ship a fixed `query_schema`, which maps onto clauz3's
  "approved named queries" pattern.
- **The specs are not authoritative.** About 2,000 tools build URLs in Python
  subclasses (for example `ensembl_tool.py:122`). Only 705 of 8,639 params have
  an `enum`. Return schemas are loose `oneOf` unions, never enforced at runtime.
  Errors come back as return values instead of being raised.
- **Risk surface.**
  - Boltz (72 tools, including spending limits, API-key creation and workspace
    archive) and NVIDIA NIM / ESM / AlphaGenome are paid hosted inference.
  - Remote BLAST uses qblast.
  - Some tools take arbitrary URLs or code: download/url tools, a Python
    executor, raw SPARQL/SQL/GraphQL, the `execute_tool` meta-tool,
    `AgenticTool` (LLM) and compose tools. These would be excluded.
  - Results are cached in SQLite by default. Decide whether cached calls count
    against call bounds.
- **Verdict.** ToolUniverse is the best inspiration for the read-only remote
  tier. Use its specs to draft wrappers (generator → hand-curated wrappers):
  host and path templates, typed args, enums where present, draft Rows from
  `return_schema`, and fixtures from `test_examples`. Our trusted code builds the
  URLs itself, sets the enums by hand, validates responses into Rows, and
  raises on error envelopes.

## Revised priorities

1. `ncbi`, `uniprot`, `ensembl`, `pdb`/`alphafold` (unchanged)
2. `variants`: gnomAD and Open Targets as fixed named GraphQL queries (promoted)
3. `ebi`: path-prefix allowlists under www.ebi.ac.uk (the most-used host)
4. `clinical`: openFDA and ClinicalTrials.gov (new; read-only)
5. `blast` with an explicit database enum and a hitlist bound; local CLI (`ngs`)
6. Money tier: `hosted_inference` (Boltz/NIM: no key/spend/delete operations,
   at most N starts) ahead of cloud-lab orders
