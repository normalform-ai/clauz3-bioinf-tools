# Feedback on the clauz3-authoring skill

Pain points found while authoring bioinformatics layers, to feed back into
`skills/clauz3-authoring/SKILL.md` in clauz3 (dev checkout:
`~/orca/workspaces/clauz3/cz3-moar-ui`).

## Round 1 (2026-10-17): all addressed upstream by 2026-10-18

| Issue | Resolution |
|---|---|
| Structured return values undocumented (`list[RowT]`, `ensures` size bounds) | New "Effects that return data" section + `references/returned-data.md` |
| Reusing `stdlib:filesystem` events from another library unexplained | `references/shared-filesystem-events.md` (import the real event classes, declare `dependencies: [stdlib:filesystem]`) |
| `python-subset.md` Known Gaps said trusted return values are not modeled | Line removed |
| Broken / checkout-relative links | Links now stay inside the skill dir; `references/library-metadata.md` added |
| Rate limits are not contract-expressible | New "Rate limits and other runtime obligations" section |

## Round 2 (open)

1. **No way to surface the execution backend at approval time.** Local CLI
   layers will route through a runner whose backend (host binary, pixi,
   podman/docker, apptainer) is user configuration, not an effect argument, so
   it is deliberately absent from the proof. The same proof is enforced only by
   audit on the host backend but by mounts on a container backend. Approval
   cards have nowhere to show that; core may want a notion of runtime
   configuration or enforcement level that is displayed, not proved.
2. **`@performs` cannot express a variable list of paths.** Event fields must
   be direct scalar parameters, so `mounts: list[str]` cannot become one
   `Read`/`Write` per element. This rules out a general `run_container` effect;
   typed wrappers with fixed path parameters work. Worth stating explicitly in
   `references/shared-filesystem-events.md`.
3. **Row fields are `str`/`int`/`bool` only.** E-values, allele frequencies,
   pLDDT, and affinities are floats; every bio layer must invent a string or
   scaled-integer encoding. (Documented as a limit; flagging the cost.)

### Found building `ncbi` (2026-10-18)

4. **Possible unsound "proved!" (needs investigation; highest priority).**
   In the first full batch run (`python -m clauz3._prove_cases`, 22 cases),
   `docs/repro/loop_count_bound_retmax5.py` reported `main: proved!`. Its
   guarantee is `requests_at_most(5)` over one `esearch(..., 5)` plus one
   `elink` per returned id: up to 6 calls, so the guarantee is false. Run
   alone, and in later batches, the same file gives `partially proved
   (timeout)` or `incomplete (theory seq)`; nothing in the trusted layer
   changed between runs. A minimal spike (`search(n)` plus `touch(uid)`)
   gives correct counterexamples for n <= 4 and timeouts for n >= 5, never
   "proved". This looks like solver nondeterminism near the sequence-theory
   limit, with an `unknown` somewhere treated as `unsat`.

   **Reproduced (2026-10-18).**
   - It happens only in batch mode: 2 of 6 batch runs reported "proved!",
     both times as the first batch run in a fresh tree.
   - Six standalone `clauz3 prove` runs of the same file, three with a cold
     `__pycache__` and three warm, all said "partially proved".
   - Suspects: solver state or a cached result shared between cases in one
     process, or a load-dependent timeout path whose `unknown` is reported
     as success.
   - Repro: copy `tests/cases/ncbi/*.py`, replace
     `requests_at_most_loop_fail.py` with `docs/repro/loop_count_bound_retmax5.py`,
     then run `python -m clauz3._prove_cases --import-root . --trusted-root
     cz3tools/ncbi/trusted cases/ncbi/*_pass.py cases/ncbi/*_fail.py` several
     times.
   - Our suite now uses bounds that fail fast, so it no longer depends on
     this path.
5. **Long timeouts for false bounds over loops.** Count bounds over loops
   whose source has `len <= 5` or more time out instead of producing a
   counterexample (true count 6, bound 5). Proof cases have to use bounds of
   4 or less to fail decisively, and approval latency suffers.
6. **Passing a trusted list result to another effect is refused.** The error
   ("passing a trusted string-list return to another effect is not
   supported: the effect could mutate an iteration source") gives no fix.
   `list(ids)` works and proves. esearch → esummary on the same ids is the
   canonical E-utilities pattern, so the error should suggest the copy, or
   the copy should be implicit when the result is not iterated afterwards.
7. **`sum` over a loop-dependent selector is unsupported**
   (`effect(f).sum(lambda e: len(e.ids))` with the call inside a loop),
   while `count()` works. "Total ids fetched" style budgets only prove for
   batched calls.
8. **Precondition lambdas cannot reference module constants.**
   `lambda db, ...: db in DATABASES` fails with "cannot resolve callable
   target DBS". The message says "callable" for a non-callable name, and the
   allowlist has to be repeated as a literal in every effect (6 copies here).
   Relation lambdas *can* capture names, so the two subsets are inconsistent.
9. **A trusted function whose body is only a docstring cannot be resolved**
   ("cannot resolve callable target touch"); adding `raise
   NotImplementedError` fixes it. The skill's mock layers write `...` or
   `pass` bodies, so this will trip other authors.
10. **clauz3 ships no `py.typed`.** External libraries running strict mypy
    see every clauz3 decorator as untyped. Workaround: a mypy override with
    `follow_untyped_imports = true`.
11. **Agent guidance does not ship.** `clauz3 install` copies
    `cz3tools/<domain>/` only, so the repo `AGENTS.md` that the skill asks for is
    not installed, and the generated skill omits it. Patterns like "copy with
    `list()`" therefore have to go in `cz3tools/<domain>/README.md`. Does the
    generated skill read that README? The skill should say which file
    reaches consuming agents.
12. **The generated skill points consumers at `builtin:clauz3-authoring`**
    ("read ... before writing a program"). That is the library-author skill,
    not the program-author one. It also renders the import as
    `import contracts as contracts`.
13. **The editable dev install reinstalls on every `uv run`**
    ("Uninstalled 1 package / Installed 1 package"), probably from
    `uv-dynamic-versioning`. Minor, but it is noise in every command.
14. **Editing files during a batch run aborts later cases** with "trusted
    layer inventory changed; start a new process". This is good behavior;
    noting it so it is not mistaken for a failure.

## Round 3: building `biocore` (2026-12-22, clauz3 0.3.0)

15. **Event fields cannot be literals.** `ServiceQuery("ncbi", db)` is refused:
    "`@performs`: ServiceQuery.service must be a parameter of the trusted
    function, not a computed value". A shared vocabulary needs constants that
    the effect fixes: which service, what kind of data leaves, which tool. We
    put them in class attributes, one subclass per service, and leave the
    resource to each subclass because most effects fix that too. Relation lambdas
    cannot read those, so `only_services` needs its own `Relation` subclass
    (`cz3tools/biocore/trusted/contracts.py`), which the differential oracle
    does not support. Accepting `str`/`int`/`bool` literals in `@performs`
    would reduce it to `ServiceEvent.all(lambda e: e.service in services)`.
16. **A contract over an event no selected library performs is refused**, which
    is right when a name has drifted but wrong for a shared vocabulary.
    `no_egress()` is refused for a program that uses only `ncbi`, where it is
    plainly true. An event class could opt in to "absent means none".
17. **Libraries in one repository cannot declare a dependency on each other.**
    `ncbi` imports `biocore`'s events. `dependencies:` takes only whole
    sources, and `install.py` rejects a source that depends on itself as a
    cycle (from reading the code, not tried), so selecting `ncbi` in a
    workspace does not bring in `biocore`.

### Found building the runner and manifest

18. **Trusted effects cannot carry a third-party decorator.** An inert decorator
    that attaches metadata (`@cli_tool(image=..., inputs=...)`) makes every
    program using the effect "skipped unsupported program body (unsupported
    decorator)". We attach it with a call after the function instead. The skill
    should state the rule and suggest that form.
19. **`@clauz3.trusted` leaves no mark at run time**, so code that exports the
    effects of a library cannot list them by importing it. We treat every public
    function in `effects.py` as an effect and raise if one lacks `@performs`.
20. **The bundled filesystem library is hard to develop against.** It is not
    importable as `cz3tools.filesystem` until installed, so test suites compute
    its path inside the clauz3 package, and mypy refuses that path because it
    lies in site-packages.

### Found building `samtools`

The programs are in `docs/repro/fluents`; run them there with
`clauz3 prove --trusted-root cz3tools/bam/trusted --import-root . PROGRAM`.

21. **A precondition cannot read a fluent.** "Index only a sorted BAM" would be
    `@clauz3.requires(lambda bam: Sorted.final[bam] == True)`, meaning the state
    just before the call. It is refused with "cannot resolve callable target
    Sorted" (`precondition_reads_fluent.py`). The state at that point is already
    a prefix of the fold that `.final` computes. Until then the order of steps is
    checked only at run time, or by a contract on the final state.
22. **Another library's effects cannot update a fluent.** After `sort` marks a
    file sorted, a filesystem `write_file`, `copy` or `remove` on that path leaves it
    marked, and "sorted at the end" still proves (`overwrite_keeps_state.py`).
    Our contract descriptions say so. An axiom over an event, such as "any
    `Write(path)` from elsewhere resets `Sorted[path]`", would close this.
23. **"Every output" needs a third state.** `.final.all` ranges over all paths,
    including ones never written, so a `bool` fluent cannot say "every BAM we
    wrote is sorted". We use `str` values with `"untouched"` as the initial one.
    The fluents reference could show this pattern.
24. **Fluents do not work in loops over query results** (documented). For
    pipelines this rules out the common "for each sample from an earlier step".
    Loops over literal lists do prove.

### Found building `uniprot` (2026-12-22)

1. **Event fields cannot be constants.** `@performs(lambda: Query("uniprot"))`
   is refused ("must be a parameter of the trusted function, not a computed
   value"). A shared event with a `service` field therefore needs either a
   pointless `service` parameter on every effect or one subclass per service.
   `UniProtQuery` is a field-less class; `count()` and `empty()` work on it.
2. **A list argument cannot be checked against an allowlist.**
   `all(a in allowed for a in e.accessions)` in a relation lambda fails with
   "unsupported call in effect lambda". So `only_accessions` is only provable
   for an effect taking one accession, and the batched endpoint
   (`uniprotkb/accessions`) had to be left out. This pushes libraries toward
   N+1 requests, the opposite of the "prefer one batched call" advice.
3. **Budgets cannot be added.** `effect(search).sum(...) +
   effect(get_entry).count() <= n` raises `TypeError` on `SumSpec`. "At most K
   entries read, however they were read" needs two separate contracts.
4. **A trusted effect cannot return a single `RowT`** ("unsupported return
   annotation"). `get_entry` returns `list[RowT]` with `len(result) == 1`, and
   the natural `[entry] = get_entry(...)` is refused too ("cannot assign to
   List"); a `for` loop or `[0]` works.
5. **Preconditions on strings block chaining.** Requiring even a length bound
   on `accession` makes `map_ids` then `get_entry(schema, m.target_id)`
   unprovable, because postconditions cannot describe row fields. The format
   check is a runtime error instead of a proof obligation.
6. **`ConjunctionSpec` is undocumented.** The skill does not say how to combine
   two specs in one contract, and `&` raises `TypeError`. The filesystem
   library's source shows the answer.
7. **The reinstall on every `uv run` (item 13 above) is `z3-solver`.**
   `uv run -v` reports a platform-tag mismatch (`macosx_13_3_arm64` wheel on
   macOS 26) and reinstalls it each time. Parallel `uv run` commands then race
   and can fail with `No module named 'z3.z3consts'`. `UV_NO_SYNC=1` avoids it.

### Found building `ensembl` (2026-12-22)

- **A violated precondition can be reported as "vacuous".** `sequence_region`
  requires `start <= end` and ensures `len(result) == end - start + 1`. Calling
  it with `end` 100 below `start` gives `vacuous assumptions are contradictory`
  instead of the precondition's message: the postcondition is assumed even
  though the precondition failed, and a negative length contradicts it. The
  program is still refused, but the agent is not told what to fix.
- **Coordinates from a lookup need three guards.** The canonical flow (look up a
  gene, then query its region) proves only after the agent checks
  `1 <= start`, `start <= end` and the span, because `ensures` cannot state
  facts about row fields. Per-row postconditions would remove this boilerplate.
- **No documented way to combine two relations in one contract.** "Every
  sequence is at most L letters" is a condition on `max_length` for one effect
  and on `end - start + 1` for another. `ContractSpec` has no `&`, and
  `ConjunctionSpec` is undocumented, so this is two contracts here.
- **Allowlist literals dominate the file.** The species list appears once per
  effect (7 copies) plus the runtime tuple (see item 8 above).
- **Two libraries in one repository break pytest doctests** ("import file
  mismatch" on `trusted/effects.py`) unless `consider_namespace_packages = true`
  is set.

### Found building `pdb_alphafold` (2026-12-22)

- **Event fields cannot be literals.** The natural design is one
  `StructureQuery(service, query)` event with `service="alphafold"` fixed per
  effect, but `@performs` takes only effect parameters. We subclass per service
  instead, which supports "no RCSB calls" but not a single
  `only_services([...])` contract.
- **Preconditions on returned values push guards onto agents.** Bounding
  `version` with `requires` made the canonical flow (`alphafold_models`, then
  `alphafold_download(m.model_id, m.version, ...)`) unprovable, because `ensures`
  cannot state a per-row fact such as `version >= 1`. We check ids and versions
  at runtime instead. Quantified row postconditions would fix this.
- **Paths built from returned strings are fragile to prove.** With
  `path = "results/" + model_id + ".cif"`, guarding `model_id` (no `/`, `.` or
  `\`) times out; guarding the full `path` with the exact first disjuncts of
  `is_plain_path` proves. An agent cannot discover this from the message
  `partially proved assertion (timeout)`. A stdlib "safe component" guard, or
  documentation of the pattern, would help.
- **`is_plain_path` lives in the private module `clauz3._path_safety`**, yet
  every library that declares `Write` needs it. It should be public.
- **`stdlib:filesystem` is not importable in a source checkout.** Each library
  repository has to locate `clauz3/stdlib/filesystem` for pytest (`conftest.py`),
  lint (`PYTHONPATH`) and the proof suite (extra roots), and mypy has to ignore
  it. A documented helper that prints the import and trusted roots would do.
- **Two libraries in one repository break pytest doctests** by default
  ("import file mismatch": every library has `trusted/effects.py`). The fix is
  `consider_namespace_packages = true`; the skill should mention it.
- **The skill does not say whether a single `Row` can be returned**, only
  `list[Row]`. We return one-row lists with `ensures(len(result) == 1)`.

### Found building `ebi` (2026-12-22, clauz3 0.3.0)

1. **Event fields cannot be constants.** `@performs(lambda: EbiQuery("chembl"))`
   is refused ("must be a parameter of the trusted function, not a computed
   value"). A library spanning several services has the service fixed per
   effect, so it cannot be an event field. We use one event subclass per
   service and resource. Allowing literal field values would replace eleven
   classes with `EbiQuery(service, resource)`.
2. **An allowlist over event classes has to be written as a denylist.**
   Without a `service` field, `only_services([...])` is a conjunction of
   `.empty()` over every class *not* listed. A new class missing from that map
   escapes the policy, so a runtime test has to check the map is complete.
   This follows from item 1. It also needs `ConjunctionSpec`, which the skill's
   relation table does not mention.
3. **Single-record lookups must return a list.** Concrete rows are modeled only
   as `list[Hit]`, so "get molecule by id" returns a one-element list with
   `ensures(len(result) == 1)`.
4. **Row fields have no float or optional type.** ChEMBL measurements become
   strings and nulls become `""`, so programs cannot compare potencies in
   proved code (see round 2, item 3).
5. **Two domains break the default pytest doctest run.** Every domain has
   `trusted/client.py`, `effects.py` and so on, without `__init__.py`, so
   `pytest --doctest-modules` stops with "import file mismatch" as soon as a
   second domain exists. Fix: `--import-mode=importlib` with
   `consider_namespace_packages = true`. The skill should recommend this.
