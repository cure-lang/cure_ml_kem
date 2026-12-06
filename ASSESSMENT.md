# ML-KEM proof status

This assessment covers the local Cure 0.38.0 work for
[Cure issue #98](https://github.com/cure-lang/cure-lang/issues/98).

Updated 2026-12-06. This is a verified shape/root/access-invariant checkpoint, not completion
of the end-to-end ML-KEM proof. No kernel admission rules or cryptographic
assumptions were added in this pass.

## What is established

### 1. Stage schedule, bounds, and totality (`MlKem.NttStages`, `MlKem.Ntt`, `MlKem.NttProof`, `MlKem.ModQ`)

`lib/ntt_stages.cure` defines a recursive `Level` type and its per-level
`len`, `blocks`, `forward_k`, and `inverse_k` tables. Both transform drivers
in `lib/ntt.cure` consume `Level` constructor-bound tails, and every recursive
worker in `lib/ntt.cure` (`zetas_from`, `inv_zetas_from`, `ntt_stage`,
`ntt_stages`, `ntt_pass`, `ntt_butterflies`, `inv_ntt_stage`,
`inv_ntt_stages`, `inv_ntt_pass`, `inv_ntt_butterflies`, `pointwise_pairs`,
`zeros_nat`, `set_at_int`, `set_at_branch`, `scale`, `poly_add`, `poly_sub`)
as well as `MlKem.ModQ.pow` / `pow_bits` is structurally recursive
on `Level` or `Nat` and certified `@total(true)` by Cure's totality checker.

`lib/ntt_proof.cure` contains 41 kernel-checked authored `Equivalent`
theorems, plus generated defining equations:

- `forward_seven`, `backward_seven`: both concrete schedules have seven stages.
- `inverse_index`: for every level, `inverse_k(l) = 2 * forward_k(l) - 1`
  (the `Done` case concerns sentinel values, not a root-table access).
- `stages_done_empty`, `stages_l2`, `stages_l128`: stage-count equations.
- `stage_coverage`: every non-terminal level satisfies
  `blocks(l) * (2 * len(l)) == 256`.
- `forward_k_in_bounds`, `inverse_k_in_bounds`: every non-terminal forward and
  inverse stage accesses only root-table entries in `[1, 127]`.
- `inverse_range_matches_forward`: every non-terminal inverse stage walks the
  exact same root slice `[forward_k(l), inverse_k(l)]` in reverse order.
- `zeros_nat_length`, `zero_poly_length`: `zeros_nat(n)` has length `n` for
  every `n : Nat`, and `zero()` has length `nat256()`.
- `set_at_branch_length`, `set_at_int_length`: updates preserve list length
  for every integer index and replacement, including out-of-range indices.
- `scale_length`: modular coefficient scaling preserves list length.
- `ntt_butterflies_length`, `ntt_pass_length`, `ntt_stage_length`,
  `ntt_stages_length`, `ntt_length`: every forward worker, arbitrary
  structural schedules, and the actual public transform preserve input length.
- `inv_ntt_butterflies_length`, `inv_ntt_pass_length`,
  `inv_ntt_stage_length`, `inv_ntt_stages_length`, `inv_ntt_length`:
  the corresponding universal inverse-transform length statements.
- `zetas_from_length`, `zetas_length`, `inv_zetas_from_length`,
  `inv_zetas_length`: the table workers produce their requested number of
  entries, and both actual tables have length `nat128()`.
- `pointwise_pairs_length`, `pointwise_length`: pair multiplication emits
  `plus(rem, rem)` coefficients; the public operation emits `nat256()`
  coefficients for arbitrary input lists. Default-valued lookups mean this
  length result does not establish that the inputs were well shaped.
- `poly_mul_length`: the complete forward-transform, pair-multiplication,
  inverse-transform, and scaling pipeline produces `nat256()` coefficients
  for arbitrary input lists. This is a shape theorem, not polynomial
  multiplication correctness or an input-access safety guarantee.
- `successor_injective`: the supporting cancellation lemma for equal
  successor natural numbers.
- `poly_add_length`, `poly_sub_length`: addition/subtraction preserve a common
  input length when supplied with a proof that the input lengths agree.
- `blocks_fuel_matches_table`: `FromNat(blocks_nat(l)) = blocks(l)` for every
  level, including zero blocks at `Done`.
- `len_fuel_matches_table`: `FromNat(len_nat(l)) = len(l)` when supplied with
  evidence that the level is nonterminal.
- `ntt_done_stage_identity`, `inv_ntt_done_stage_identity`: directly invoking
  either terminal stage leaves every input list unchanged, for any root list.
- `transport_length`, `transport_product_length`: supporting equality transport
  for unary/binary function definitions, preserving the original wrapper-length
  statements without evaluating a concrete symbolic transform.

Recursive stage/table/pair workers are intentionally opaque across module
boundaries. The proofs use generated, kernel-checked constructor equations
instead of normalizing whole transforms. Constructor fields precede unaffected
arguments, for example `ntt_stages.L2(rest, f, zs)`. The pair-length successor
case uses explicit congruence and the checked `plus_succ_right` theorem.

Both executable stage entry points now pass `len_nat(l)` and `blocks_nat(l)`
directly to their workers. Their former `of_int` stage-fuel calls are gone.
`len_nat(Done)` remains zero while the integer `len(Done)` sentinel is two;
zero block fuel means neither length is used at that terminal stage. The
universal no-op theorems above establish this behavior without a shape premise.
This is not a theorem about `of_int`; the conversion was removed from the
stage path instead. `MlKem.Ntt.zeros(count)` and other unrelated APIs still
use the trusted conversion.

An excluded direct substitution first hit the 4 GiB ceiling. Replacing the
14 stage-equation rewrites with `cong`/`trans` avoided that memory growth but
still exceeded 120 seconds at public wrapper conversion. Checked function-level
reflexivity and the two transport helpers removed the need to unfold concrete
stage pipelines. The excluded full probe then checked in 4.48 seconds, and the
promoted 41-theorem container checks in 3.73 seconds at 542,224 KiB. No
function-extensionality axiom, weaker statement, or compiler/kernel change was
needed for this fuel milestone.

`set_at_int` retains the standard update's behavior outside the list, and
structural `poly_add`/`poly_sub` retain truncation to the shorter input.
Regression tests cover negative/past-end updates and unequal-length arithmetic.
The unconditional shape/table theorems above do not by themselves establish
access validity. Section 4 gives separate conditional index-range/list-shape
trace results; generic lookup/default refinement is still not supplied.

### 2. Modular arithmetic and butterfly proofs (`MlKem.ButterflyModel`, `MlKem.ButterflyProof`)

`lib/butterfly_model.cure` models the FIPS 203 forward and inverse butterflies
over `Std.Proof.IntOrder`'s total inductive `Int` operations and defines the
universal modular congruence family `CongMod(q, x, y)` (`x - y == q * k`).
It proves universally for all integers:

- integer ring laws extending `Std.Proof.IntOrder` (`multiply_int`
  distributivity, negation, associativity, and subtraction identities);
- exact single-butterfly round-trip identities:
  - `butterfly_roundtrip_hi`: `(a + z*b) + (a - z*b) == 2 * a`
  - `butterfly_roundtrip_lo`: `z_inv * ((a - z*b) - (a + z*b)) == (-(z_inv * z)) * (2 * b)`
- `CongMod` reflexivity, symmetry, transitivity, and congruence under
  addition, negation, subtraction, and right multiplication;
- `butterfly_inverse_hi_mod` and `butterfly_inverse_lo_mod`: whenever
  `z_inv * z ≡ -1 (mod q)`, `inv_butterfly(fwd_butterfly(a, b, z), z_inv)` is
  congruent to `(2 * a, 2 * b) (mod q)`;
- `seven_doublings_eq_128`: seven stage doublings multiply by `128 = 2^7`;
- `normalise_factor_mod`: whenever `inv_factor * scale_factor ≡ 1 (mod q)`,
  multiplying `scale_factor * x` by `inv_factor` recovers `x (mod q)`.

`lib/butterfly_proof.cure` is a `proof` container with 11 kernel-checked
`Equivalent` theorems exposing the universal butterfly round-trip equalities,
`forward_schedule_scales_by_128`, `backward_schedule_scales_by_128`, and
concrete `MlKem.ModQ` checks (`mod_q(3329) == 0`, `mod_q(-1) == 3328`,
`add(3328, 2) == 1`, `sub(0, 1) == 3328`, `mul(128, 3303) == 1`, and the
`L128` / `L64` root-pair identities `mul(1729, 1729) == 3328` and
`mul(2580, 3289) == 3328`).

### 3. Actual generated root-table products (`MlKem.NttRoots`, `MlKem.NttRootProof`)

`lib/ntt_root_proof.cure` adds three authored equality theorems:

- `generated_root_table`: all 128 entries of the executable `zetas()` generator
  equal `root_table_snapshot()`. The snapshot is not an assumed table and does
  not replace the generator in the runtime NTT.
- `snapshot_stage_root_pairs(l)`: for every `Level`, the structural pair checker
  returns `True()` on the snapshot. Nonterminal stages check the forward slice
  against its reverse, covering `1 + 2 + 4 + 8 + 16 + 32 + 64 = 127` products,
  each equal to `3328` under the actual primitive `MlKem.ModQ.mul`.
- `actual_stage_root_pairs(l)`: checked congruence and transitivity transport that
  result to `zetas()`, so it is a theorem about the generated table itself.

Directly recomputing the generated table at every lookup exceeded the
120-second deadline. The checked snapshot bridge avoids that repeated work.
`MlKem.Bits` now implements its five bitwise wrappers using Cure's existing
kernel-computable integer operators, which emit the same Erlang BIFs as the
former extern wrappers. Signed bignum and negative-shift regressions compare
them against independent runtime BIF bindings. The public bounded power
computation and its small helpers are exposed as needed; the recursive
`pow_bits` worker remains opaque and structurally total.

The root checker and the running stage workers now use the same structural
`blocks_nat(l)` counts. These root-product theorems do not establish every worker's actual
access bound or a universal primitive-`ModQ`/inductive-`CongMod` refinement.
An excluded probe claiming product `3327` for actual entry 1 was rejected
with E093. No false statement or proof hole was admitted.

### 4. Conditional NTT access invariants (`MlKem.NttIndices`, `MlKem.NttAccess`, `MlKem.NttAccessProof`)

`lib/ntt_access_proof.cure` contains 27 authored equality theorems:

- `forward_counters_bounded`, `inverse_counters_bounded` check every counter
  step for all level constructors using the executable structural fuel.
  Butterfly indices lie in `[0, 255]`; used stage roots lie in `[1, 127]`.
  Root zero exists but is not part of those FIPS stage slices. Zero iterations
  perform no bound checks on unused sentinel counters.
- `forward_step_formula`, `inverse_step_formula` connect each actual runtime
  single-butterfly function to its explicit functional read/update formula.
  Both formulas use the shared low/high indices and preserve update order.
- `forward_step_length`, `inverse_step_length` preserve coefficient length.
  The existing universal `set_at_int_length` theorem also covers the
  intermediate list between the two updates.
- `forward_worker_step`, `inverse_worker_step`, `forward_pass_step`,
  `inverse_pass_step` are checked one-step coupling equations for the actual
  butterfly and block workers, obtained from their defining equations.
- `forward_butterfly_accesses_bounded`, `inverse_butterfly_accesses_bounded`
  carry a 256-element shape premise and a counter-bound premise through the
  actual single-step outputs.
- `forward_pass_accesses_bounded`, `inverse_pass_accesses_bounded` additionally
  carry a 128-entry root-table premise through actual butterfly-worker outputs
  between blocks.
- `forward_stage_accesses_bounded`, `inverse_stage_accesses_bounded` instantiate
  those recurrences with the exact stage lengths, counts, and initial cursors.
- `forward_schedule_accesses_bounded`, `inverse_schedule_accesses_bounded`
  carry the invariants through actual stage outputs for arbitrary schedules.
- `ntt_accesses_bounded`, `inv_ntt_accesses_bounded` instantiate the actual
  forward/backward schedules and `zetas()`, using the checked table-length
  theorem. Their remaining explicit premise is `list_nat_len(f) = nat256()`.
- `and_true`, `and_left_true`, `and_right_true`, `same_nat_reflexive`,
  `shape_from_length`, `butterfly_access_step`, and `pass_access_step` are
  the supporting Boolean/shape composition equalities.

The runtime now shares six small index/cursor helpers with the counter
checkers. Forward/inverse single-step functions were extracted without
changing their arithmetic, read defaults, update order, or worker recurrences.
The value-aware predicates in `MlKem.NttAccess` use those actual steps and
actual worker/stage outputs, not an independently computed coefficient model.

These are conditional equations about explicit pure trace predicates and
their coupling to the current runtime code. They are **not** a compiler-enforced
operational access-effect system, a proof of generic native-indexed
`Std.List.nth`/default refinement, or new dependent public API signatures.
Exact coefficient/root lengths 256/128 are premises, not runtime assumptions
silently admitted by the kernel. Pointwise and full multiplication access
composition remain open. Malformed-input behavior is preserved, not certified
as cryptographically valid.

### 5. Kernel-replayable `.cureproof` export and verification

In `../cure-lang`, `Cure.Project.Proof` and `Cure.Project.Proof.Verifier` now
export and replay `:kernel_proof` certificates:

- `Cure.Project.Proof.collect/1` checks every `lib/**/*.cure` file without
  suppressing compile errors, fixes `deposit/1` so multiple certificates are
  accumulated rather than clobbered, and exports a `:kernel_proof` certificate
  for every `proof` container (`MlKem.ButterflyProof`, `MlKem.NttProof`,
  `MlKem.NttRootProof`, `MlKem.NttAccessProof`).
- `Cure.Project.Proof.Verifier.verify_one/2` replays every theorem in a
  `:kernel_proof` certificate directly through `Cure.Core.Kernel.check_def_type/2`
  and `Cure.Core.Kernel.check_def/2`, verifying owner matching, statement
  equality, absence of holes/externs, and totality certification.
- `../cure-lang/cure verify --strict` collects and replays all four certificates
  (82 authored theorems across four proof containers, plus generated equations)
  and fails closed on tampered bodies, statements, holes, missing definitions, or
  non-total proofs.

## What is not proved

These theorems establish stage schedules, bounds, totality of `MlKem.Ntt` and
`MlKem.ModQ.pow`, universal single-butterfly inverse algebra modulo `q`,
7-stage `128`-scaling/normalisation, all actual stage root-pair products, and
conditional forward/inverse NTT index-range/list-shape trace invariants.
They do **not** yet establish:

- end-to-end 256-point `inv_ntt_normalised(ntt(f)) = f` or `poly_mul`
  equivalence to schoolbook multiplication in `Z_q[x]/(x^256 + 1)`;
- pointwise access invariants and full `poly_mul` access composition;
- generic native-index list-lookup/default refinement or public dependent
  input-safety signatures, beyond the stated conditional trace invariants;
- equivalence between primitive `%`-based `MlKem.ModQ` and `CongMod(3329, _, _)`
  for arbitrary open integer inputs;
- totality of higher-layer integer-counter workers outside `MlKem.Ntt` and
  `MlKem.ModQ` (e.g. `lib/bits.cure`, `lib/poly.cure`, `lib/sample.cure`,
  `lib/kpke.cure`, `lib/mlkem.cure`);
- K-PKE or ML-KEM correctness, or cryptographic security.

The multiplication-length composition initially exceeded 2 GiB and then the
authorized 4 GiB cap (after 48.64 seconds). Bounded stack sampling localized two
elaborator costs: full normalization of an expected equality goal before
implicit solving, and conversion of incompatible partial application spines
before comparing complete applications. The companion compiler now exposes
goal heads first, retains full normalization as a checked compatibility
fallback, and tries whole-application conversion first for distinct rigid
global heads. The previous congruence path remains available on a miss.
No trusted normalizer, conversion, or proof-admission rule was changed for
this fix; temporary Core experiments and diagnostic hooks were removed.

With the normal rebuilt compiler, the original standalone composition checked
in 4.23 seconds at 615,112 KiB peak scope memory. The theorem was then added to
`MlKem.NttProof`; that complete container checked in 4.32 seconds at 614,400 KiB.
Whole-library canonical compilation and strict replay both passed before the
obsolete pending draft was removed. The statement and proof composition were
not weakened.

All 127 stage root pairs now have both kernel-checked primitive-product
theorems and exhaustive runtime coverage. There is still no universal theorem
connecting those primitive computations to the inductive integer/congruence
model. The existing round-trip, schoolbook multiplication, and ACVP-vector tests are
runtime evidence, not substitutes for the missing bridge proofs.

### Cryptographic and runtime trust boundaries

- Missing NTT/K-PKE/KEM composition, encoding round trips, and parameter/size
  invariants remain open correctness obligations.
- No IND-CCA2 security proof, reduction to module-lattice assumptions, or
  cryptographic security certification is supplied.
- Arbitrary malformed keys, ciphertexts, lengths, bit widths, and parameters
  are not covered by dependent input-safety guarantees.
- No constant-time, secret-independent allocation/garbage-collection, or
  side-channel guarantee is made for the BEAM implementation.
- OTP hash/XOF and CSPRNG functions remain foreign trust roots. Remaining
  integer-to-natural conversions outside stage fuel, bitwise/binary FFI, BEAM runtime,
  and Cure compiler/kernel are implementation boundaries too.

## Validation

Use the rebuilt sibling compiler, rather than a stale installed executable:

    python3 scripts/cure_bounded.py check lib/ntt_proof.cure
    python3 scripts/cure_bounded.py check lib/butterfly_proof.cure
    python3 scripts/cure_bounded.py check lib/ntt_root_proof.cure
    python3 scripts/cure_bounded.py check lib/ntt_access_proof.cure
    python3 scripts/cure_bounded.py compile lib
    python3 scripts/cure_bounded.py test --doctests
    python3 scripts/cure_bounded.py verify --strict
    python3 scripts/cure_bounded.py fmt --check

The runner uses a systemd user scope with `MemoryMax=4G`, `MemorySwapMax=0`,
`timeout`, and an independent 120-second process-group watchdog. One BEAM
scheduler serializes independent compiler component checks inside that budget.
`--self-test` exercises the independent watchdog with a SIGTERM-ignoring process;
its expected timeout status is 124.

The host's uutils `timeout` alone did not reliably terminate the observed
checker. The earlier suspended scope was killed and its memory release
confirmed. Do not remove the watchdog or silently raise proof limits; record
explicitly authorized budget changes and their measured outcomes.

At the root-table checkpoint, the new root container checked in 37.44 seconds at
534,020 KiB peak scope memory. Whole-library canonical compilation passed in
61.89 seconds at 1,239,528 KiB. All three certificates replayed strictly in
62.09 seconds at 528,580 KiB, and all 171 runtime/doctests passed in 72.71 seconds
at 1,410,344 KiB. The guard remained 4 GiB/120 seconds with zero swap.

After structural stage fuel was promoted, whole-library compilation passed in
63.46 seconds at 1,287,380 KiB and all three certificates replayed strictly in
64.89 seconds at 592,772 KiB. All 180 runtime/doctests passed in 22.41 seconds
at 930,368 KiB using the published compiled library. Nine new tests include
288 stage-output comparisons against test-only former `of_int` calls: all
eight levels, both directions, coefficient lengths 0/1/2/255/256/257, and
root-list lengths 0/1/128. They also compare fuel tables and terminal no-op
behavior. These are runtime preservation checks, not an admitted FFI proof.
Excluded false claims for an L2 block count of 63 and for equality of the two
different terminal length sentinels both failed with E093. Formatting and
both repositories' whitespace checks pass. All proof guards remain unchanged.

At the conditional-access checkpoint, the final 27-theorem access container
checked in 8.63 seconds at 478,404 KiB. Whole-library canonical compilation
passed in 71.64 seconds at 1,307,352 KiB; all four certificates replayed strictly
in 79.87 seconds at 551,588 KiB. All 197 runtime/doctests passed in 85.79 seconds
at 1,317,160 KiB. The original 288 stage comparisons now use independent
test-only copies of the former inline butterfly/pass loops, not the new shared
helpers or actual workers. Eight additional single-step comparisons cover
negative/past-end indices, zero width, and negative width. Fifteen new access
tests cover counter boundaries, valid full/stage traces, false shapes, and
zero-iteration behavior. Excluded false root-cursor, short-input trace, and
forged coefficient-length claims all reached dependent checking and failed
with E093. No compiler/kernel change was needed for this access milestone.

The root work exposed further eager normalization in the elaborator's union
and Sigma-head probes and in generated defining equations. Head probes now
use WHNF. Equation generation exposes the owner's constructor branch without
normalizing stored field computations, retaining the old full-NF fallback for
kernel-rejected convoy candidates. Both paths still kernel-check and totality-
certify generated theorems; no trusted Core evaluation/conversion rule changed.
The new bounded equation regression failed before the fix, and all 17 focused
equation tests passed afterward.

Compiler checkpoint `b294de415` passed a fresh pre-commit run of all 3,269
Core/elaborator and focused algebra-formatter tests. A separate fresh VM
completed all 459 documentation snippets and 92/92 module documentation checks,
closing the earlier interrupted combined-run gap without increasing memory.
The normal compiler build validated all 92 standard/trusted modules, and
`mix quality.ci` passed. These compiler-only commands used bounded 4 GiB,
zero-swap scopes; the proof commands retained their 120-second watchdog.

The standard non-aggressive Cure formatter normalized the existing source
and test files. Its algebra renderer initially introduced trailing layout
spaces, making canonical formatting conflict with `git diff --check`.
A narrow compiler formatter fix now applies its existing protected-span
whitespace cleanup before the existing AST round-trip verification. The new
multiline-let regression failed before the fix; idempotence and multiline
literal-space preservation are covered. All 68 focused formatter/kernel
regressions pass. Both `fmt --check` and `git diff --check` are clean.

Existing kernel, elaborator, and lockfile edits were preserved. In addition
to the formatter fix/tests, the already-modified constructor regression was
formatted without changing its assertions.

Fresh compiler-only builds/tests used a 4 GiB, zero-swap scope after rebuilding
the full standard library exceeded 2 GiB. During that initial checkpoint,
ML-KEM commands retained 2 GiB/45-second limits; the later user-authorized
4 GiB retry is recorded above. The broader combined
Core/elaborator/compiler-directory run hit its 4 GiB ceiling. An isolated
compiler-directory run also exceeded its 360-second deadline. Neither broader
run is reported as passing. The Core/elaborator and documentation gates were
then rerun in fresh VMs and completed successfully after the formatter fix.
The later composition-fix Core/elaborator/doc run reported above also passed;
the broader compiler-directory suite has not been reclassified as passing.
