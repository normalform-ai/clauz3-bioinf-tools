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
