---
name: lean-certify
description: >-
  Proof-carrying Lean 4 certification pipeline for R/Python analysis outputs: mirror an
  analysis state machine in dependency-free Lean core, prove universal invariants, pin the
  locked dataset with differential testing, and gate it with adversarial bug injection and a
  crash-safe exit-code contract. Use on "/lean-certify", when asked to formally verify,
  certify, or proof-carry an R/Python computation (coverage engines, survival/CCW pipelines,
  sensitivity bands), when creating a new pc_* certification project, or when
  acceptance-testing one against the gate contract. Do NOT trigger for ordinary code review
  (stress-test), risk gating (preflight), or Lean-unrelated manuscript work.
---
# Lean-Certify

A thin orchestration skill for the PC-* (proof-carrying) certification pattern. It holds
the cross-project gate contract and pointers only. Domain theorems, Lean code, and
project-specific pitfalls live in the reference repos — do NOT copy them here (they rot).

## Reference implementations

| Project | Path | Status | What it exemplifies |
|---|---|---|---|
| PC-PrEP | `C:\dev\pc_prep` | **Conforming** | Coverage state machine, priority resolution, oral-cap monotonicity + exact band check, QA report exemplar (`QA_REPORT.md`), pinned `lean-toolchain`, exit-code contract 0/1/2 with crash-safe `main` wrapper |
| PC-TTE | `C:\dev\pc_tte` | **Partially conforming** | CCW state machine, field-general (`CommField`) Surv-AIPW martingale remainder theorems, R bridge + Python hostile-DGP benchmark. Fixed 2026-12-27: `lean-toolchain` pin, F1 try/catch wrapper, `QA_REPORT.md` (`QA_REPORT.md` §1–§5). Remaining gap: Float+tolerance EIC gate without NaN/Inf rejection (F4, open); no monotonicity/band subcommand (F3 empty-input fail-open documented, harness-mitigated) |

When certifying or instantiating the pattern, read the reference repos first; they are the
source of truth. pc_prep is the acceptance reference. pc_tte still needs parity on its
remaining gap (NaN/Inf rejection in the EIC gate) before it can serve as a template — flag
any further divergence you find; the gaps above are known defects, not precedents.

## Architecture (one paragraph)

The pipeline splits into an **Untrusted ML Oracle** (R/Python fits the analysis) and a
**Verified Structural Core** (native Lean 4 binary): a pure Lean state machine mirrors the
analysis semantics with zero external dependencies (`packages = []`, no Mathlib), and
universal theorems quantify over *all* inputs (partition conservation, boundedness,
monotonicity). Verification takes two distinct forms — **each subcommand must declare
which it uses**: (a) *differential recomputation* — the certifier recomputes outputs
day-for-day/row-for-row inside the proved engine and diffs against exported oracle
artifacts (pc_prep `certify-coverage`, pc_tte `certify-clones`); (b) *in-Lean identity
checking* — the certifier verifies a theorem-level identity over imported rows with no
oracle artifact compared (pc_tte `certify-eic`: empirical bias vs the in-Lean remainder
sum; the cross-check against the oracle lives in `verify_ccw_from_r.R`, not the binary).
Manuscript wording must say *dataset-relative equivalence plus universal invariants*, not
proved semantic equivalence (pc_prep F3).

## The gate contract

Every certification run, in order. Gates 1–5 are preconditions: if any fails, nothing
downstream is meaningful.

1. **Evidence preservation first.** Neither reference repo is git-tracked — there is no
   VCS recovery. Snapshot inputs and prior artifacts into a new versioned output dir
   (e.g., `r_cert_out_v2/`) *before* any command that could overwrite them. Pre-fix
   evidence is never overwritten.
2. **Toolchain hermeticity (both sides).** `lean-toolchain` pins an exact
   `leanprover/lean4:v*` version; a missing pin is a blocker, never build against elan's
   floating default. The oracle needs its own lock: record R/Python and package versions
   (pc_prep's bridge needs 4 CRAN packages) and parameterize absolute external data
   paths — a Lean pin does not make the oracle reproducible.
3. **Zero dependencies.** `lake-manifest.json` has `packages = []` (verify by running the
   check, not by reading a claim); only Lean core imports.
4. **Zero escape hatches.** grep all `*.lean` for `sorry`, `admit`, `axiom`,
   `native_decide`, `unsafe`, `implemented_by`, `@[extern]`, `partial`, `opaque`, and
   `set_option` overrides (doc comments excluded).
5. **Build from source.** `lake build` succeeds; never trust a shipped binary without it.
6. **Crash ≠ detection.** Missing/unreadable input, CLI misuse, and parse errors exit
   **2** (never 1). Verify empirically with a missing file *before* running any
   adversarial suite — an uncaught exception exiting 1 would let a crash score as
   successful bug detection and invalidate every injection that follows (pc_prep F1).
7. **Clean certifications PASS — and bind the input.** The certifier recomputes the
   locked dataset and exits **0**, byte-comparable to the saved oracle outputs. Reject
   degenerate passes: require `N > 0`, an expected row count, and ideally an input hash;
   an empty/header-only CSV otherwise yields `N=0`, zero violations, `CERTIFIED: PASS`,
   exit 0 on both reference binaries (empirically confirmed). An oracle-side
   `stopifnot(nrow == 239L)` is an oracle lock, not a Lean gate.
8. **Adversarial injections FAIL.** A project-specific bug-injection taxonomy (e.g.,
   pc_prep: bound violations, partition breaks, priority flips, tier drift, edge-case
   leaks, non-monotone bands — the last has no target in pc_tte) must each exit **1** with
   named violations, previously demonstrated. Enumerate checks **per subcommand**:
   coverage differs from monotonicity (pc_prep's `certify-monotonicity` skips the
   `[UNKNOWN_ID]`/`[DUPLICATE_PARTICIPANT]` checks `certify-coverage` performs); assume no
   parity you haven't read.
9. **Numeric-domain gate.** State per subcommand whether gating is integer-exact
   (`Nat`, pc_prep) or tolerance-based (`Float` + `tol`, pc_tte `certify-eic`). Where
   Float comparisons gate, NaN/Inf must be rejected explicitly: `NaN > tol` is `false`,
   so a NaN bias row passes silently without a guard.
10. **QA report.** Findings table (claim / method / result), fixes with before/after,
    documented low-severity items, full regression evidence. Template:
    `C:\dev\pc_prep\QA_REPORT.md`.

## Known traps (cross-project)

- **Exit-code collision:** bare `IO.FS.readFile` in `main` → uncaught exception → exit 1,
  indistinguishable from CERTIFIED FAIL. Wrap `main` in try/catch returning 2. Fixed in
  pc_prep (F1) and ported to pc_tte (2026-12-27); verify the wrapper exists in any new
  instance.
- **Overclaimed theorems:** a theorem proved by definitional unfolding (`⟨rfl, rfl⟩`) is not
  a behavioral witness. Bug witnesses need a concrete input where buggy and fixed semantics
  *diverge* (e.g., pc_prep F2: `visitIntervalUnguarded` + `dayZeroInjVisit`).
- **Empty-input fail-open:** `parseCsvLines` accepts header-only CSVs; zero rows → zero
  violations → PASS at exit 0. No non-degeneracy guard exists in either reference binary —
  gate 7 compensates from the outside.
- **Silent NaN/Inf pass:** `certify-eic` gates on `Float.abs (…) > tol`; NaN comparisons
  are `false`, so NaN/Inf rows record no violation. Reject non-finite values explicitly.
- **Rounding display drift:** integer half-up formatting vs R's IEC 60559 half-to-even
  `round()` can disagree at .05 boundaries. Display-only divergence is acceptable when
  documented — but note pc_tte's EIC gate is Float-tolerance, not integer-exact, so the
  "integer-exact gating" norm holds only where it holds. (pc_prep F4)
- **Precondition honesty:** checks enforced in the certifier's IO layer (e.g., sorted
  timeline, unknown ids) are runtime gates, not proved invariants — report them as such,
  and enumerate which subcommands enforce them (coverage does; monotonicity does not).
- **Theorem numbering in reports** must match the source files; verify, don't transcribe.

## Non-goals

- Not a Lean tutorial. Toolchain specifics (lemma names, `simp` sets, `omega` behavior)
  belong to the pinned version in each repo and rot if duplicated here.
- Not a code template library. New instances fork **pc_prep** (the conforming reference);
  forking pc_tte inherits known defects until it reaches parity.
- Not a hermeticity guarantee for the oracle — gate 2 covers that separately; a Lean pin
  alone does not make an R/Python pipeline reproducible.
- Not a replacement for the oracle's own tests — it certifies the oracle, it doesn't
  absorb it.
- Exit 0 on degenerate input is never acceptable, regardless of what the binary prints.
