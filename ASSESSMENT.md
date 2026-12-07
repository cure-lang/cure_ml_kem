# ML-KEM proof status

This assessment covers the local Cure 0.38.0 work for
[Cure issue #98](https://github.com/cure-lang/cure-lang/issues/98).

Updated 2026-12-07. This is a verified shape/root/access-invariant checkpoint, not completion
of the end-to-end ML-KEM proof. No kernel admission rules or cryptographic
assumptions were added in this pass.

The pushed baseline is compiler `b294de415` with ML-KEM checkpoint `c252c1b`
(82 authored equalities and 197 runtime tests). This assessment also covers the
subsequent pointwise/multiplication and lookup/arithmetic continuations, which
are not part of that ML-KEM commit. The current inventory is 206 authored
equalities in ten containers, with 303 passing runtime/doctests and nine
additional file-only validation-boundary tests.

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

`lib/ntt_access_proof.cure` contains 36 authored equality theorems. The first
27 cover the NTT traces:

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

The nine pointwise/pipeline additions are:

- `pointwise_counters_bounded`: all 128 pair counters use coefficient indices
  `2*i` and `2*i+1` in `[0, 255]`.
- `pointwise_worker_step`: the actual pair worker's four reads, coefficient
  formula/output order, and successor recurrence match its checked equation.
- `binary_definition_at`, `pointwise_definition`,
  `poly_mul_pipeline_definition`: function-level equality application couples
  the public wrappers to their worker/pipeline definitions without evaluating
  symbolic transforms or assuming function extensionality.
- `pointwise_access_step`, `pointwise_accesses_bounded`,
  `pointwise_entry_accesses_bounded`: structural induction carries explicit
  256-element premises for both unchanged input lists through the actual pair
  cursor recurrence and the fixed 128-pair entry call.
- `poly_mul_accesses_bounded`: two checked 256-element input premises compose
  both forward-transform traces, the pointwise trace on actual transformed
  values, and the inverse trace on the actual pointwise output. Existing length
  theorems establish every intermediate shape. Scaling traverses structurally
  and adds no numeric-index accesses.

The runtime now shares nine small index/cursor helpers with the counter
checkers. Forward/inverse single-step functions were extracted without
changing their arithmetic, read defaults, update order, or worker recurrences.
The value-aware predicates in `MlKem.NttAccess` use those actual steps and
actual worker/stage outputs, not an independently computed coefficient model.

These are conditional equations about explicit pure trace predicates and
their coupling to the current runtime code. They are **not** a compiler-enforced
operational access-effect system or new dependent public API signatures.
Their relationship to generic lookup is addressed separately below.
Exact coefficient/root lengths 256/128 are premises, not runtime assumptions
silently admitted by the kernel. Conditional pointwise and multiplication
access composition is now covered. The separate generic lookup/default
relationship below is also checked, but native numeric bounds have not yet been
connected to successful `Some` evidence. Functional product correctness remains
open. Malformed-input behavior is preserved, not certified as cryptographically valid.

### 5. Generic native-index lookup/default refinement (`MlKem.LookupProof`)

Five authored equalities relate the actual `Std.List.nth` and `Std.List.at`
for every small element type, arbitrary list, native integer index, and default:

- `lookup_branch` transports the default extraction through the shared Boolean
  branch. Its helpers retain the actual `pickup` representation.
- `nth_is_at_default` proves `nth(values, index, default)` equals
  `lookup_default(at(values, index), default)` by structural list induction.
  `lookup_default` is a checked wrapper of the actual `Std.Option.unwrap`.
- `nth_of_some` and `nth_of_none` recover the value/default from explicit
  checked equalities about the actual `at` result.
- `nth_default_independent` composes the successful-lookup result for any two
  defaults.

No native arithmetic laws are needed: both lookups use the same index test
and decrement, including for negative/past-end inputs. The missing step is
proving that the existing native numeric-bound predicates imply successful
lookup. No dependent guard was added to the runtime API.

### 6. Concrete arithmetic/congruence bridges (`MlKem.ArithmeticProof`, `MlKem.ModQBridge`)

The new arithmetic container has 18 authored equalities. Four structural
transport lemmas connect `add_nat_succ`, `add_int`, `scale_nat_int`, and
`multiply_int` on nonnegative embeddings to natural-number addition and
multiplication. Three literal checks pin structural constants 3303/3329/127.
Two product theorems check 422784 and 422783 respectively. Symbolic
subtraction/composition helpers then establish
`sub_int(multiply_int(3303, 128), 1) = multiply_int(3329, 127)`.
The remaining equalities connect the concrete primitive product to the model,
check the actual ModQ product is one, and establish the signed-residue
quotient-one difference using successor/predecessor cancellation.

Five ordinary checked `CongMod` functions in `MlKem.ModQBridge` package:

- the normalization factor's inductive quotient-127 witness;
- cancellation of `3303 * (128 * x)` modulo 3329 for arbitrary inductive-model
  integer `x`, with no inverse-factor premise;
- the corresponding concrete primitive multiplication's congruence;
- refinement of actual `ModQ.mul(3303, 128)` to the inductive unreduced product;
- refinement of actual `mod_q(-1)` to `-1` with witness one.

These functions are not counted as additional `Equivalent` theorems.
No arbitrary open primitive multiplication or signed-remainder law is supplied.
In particular, these finite bridges do not yet transport every generated root
pair into the inductive model or prove the executable normalized NTT round-trip.
The runtime algorithms and compiler/kernel sources are unchanged by this milestone.

### 7. Successful native lookup domains (`MlKem.LookupDomainProof`)

Twenty-three new equalities establish more than numeric counter predicates:
for arbitrary length-256 coefficient lists and length-128 root lists, all
actual `Std.List.at` operations in the corresponding enumerated native-index
tables return `Some`. The root table includes index zero, even though NTT
stages consume only 1–127.

`selectors256` checks definitional equality between a table of actual native
lookup functions and structural natural-index selectors. `selectors128`
projects a checked prefix of that equality. Function equality is checked by
conversion; no extensionality assumption or lookup replacement is introduced.
`at_nat_present`, `lt_plus_successor`, `shape_bound`, and
`structural_table_present` provide the structural bound/shape induction.
`native_coefficient_table_present` and `native_root_table_present` transport
that result back to actual native lookups.

`nth_values_are_selected` couples the actual native `nth` sequence to these
selectors using the previously checked generic lookup/default result.
Selection/default-independence support leads to checked coefficient/root
default-independence theorems. `structural_reads_skip`,
`structural_reconstruct`, and `native_reconstruct` additionally establish that
the complete native read sequences reproduce the original lists, for any
default. `coefficient_reads_reconstruct` and `root_reads_reconstruct`
instantiate the exact 256/128 domains.

All coefficient values are arbitrary; these are not fixture-only statements.
The tables are proof-side helpers and do not alter runtime NTT workers.
The general implication from an arbitrary native Boolean range premise to
successful lookup/membership remains open, as do public dependent guards,
an operational access-effect system, and cryptographic correctness.

### 8. Actual pointwise-worker fallback refinement (`MlKem.PointwiseRefinementProof`)

Nine new equalities connect finite successful-lookup evidence to executable
worker results:

- `pointwise_selector_schedule` checks that the actual shared low/high cursor
  schedule is exactly the native 0–255 selector table.
- `nth_defaults_present` turns checked successful-lookup evidence into equality
  of actual `nth` reads with arbitrary defaults.
- `pair_result_cong` transports the four input equalities and recursive tail
  through the unchanged modular pair formula and output order.
- `worker_defaults_stable` inducts on actual pair-worker fuel, using the running
  worker's generated `.S` equation and checked successful reads for both inputs.
- `entry_reads_present` obtains those read premises from a checked length-256
  input premise and the existing native-domain theorem.
- `pointwise_defaults_unobservable` instantiates the actual public pointwise
  entry call with four independently chosen default parameters.
- `zero_defaults_match` proves the reference with zero defaults equals the
  actual worker for arbitrary inputs, indices and fuel, including malformed
  inputs; it needs no shape premise.
- `finish_product_cong` transports an intermediate product equality through
  the actual inverse transform and scaling.
- `poly_mul_pointwise_defaults_unobservable` composes the result through actual
  `poly_mul`, using checked forward-transform lengths for both intermediate
  inputs and the existing checked pipeline-definition equation.

The reference lives in `MlKem.PointwiseRefinement`; the running NTT/pointwise
code was not edited in this continuation. Its four defaults correspond to
the actual `a0`, `a1`, `b0`, `b1` reads. Only the pointwise-stage defaults are
varied in the full-product theorem. These statements establish output equality,
not evaluation-order, timing/allocation, or operational access-effect properties.
General native-bound implications, whole-transform fallback-output equality,
universal primitive arithmetic refinement and functional NTT/KEM correctness
remain separate obligations.

### 9. Native membership and conditional forward/inverse refinement (`MlKem.NttRefinementProof`)

Twenty-eight checked equalities supply:

- selector-table length, natural-position membership elimination, and
  native-function equality transport into actual lookup success;
- coefficient/root instances using checked length-256/128 premises;
- actual `nth` fallback equality and binary read congruence;
- forward/inverse single-step fallback refinement, preserving both ordered
  coefficient updates;
- recursive `ntt_butterflies`/`inv_ntt_butterflies` fallback equalities with
  explicit successful-read traces following **actual** intermediate states;
- unconditional zero-default step/worker reference matching for arbitrary
  inputs, indices, widths and structural fuel;
- checked coefficient positions 0/128/127/255, first/last L128 butterfly
  instances for both directions, and root positions 1/127;
- combined root/coefficient default transport for actual butterfly blocks.

The proof-side references and traces are in `MlKem.NttRefinement`. No running
worker code changed. The recursive-worker theorems require checked read-success
premises. The separate schedule proof below now discharges the actual public
read-success predicates from input shape alone. Selector membership remains
explicit evidence, not an assumed consequence of
native range tests. `selector_at` has a default case, but checked position
bounds prevent using that fallback to manufacture a successful-read proof.

These results do not prove universal primitive arithmetic or signed remainder,
butterfly mathematical inverse correctness beyond existing model results,
public dependent guards, operational access effects, side-channel properties,
or full NTT/KEM correctness. A separate attempt to prove the true open
primitive predecessor identity by reflexivity is rejected with E093; that is
an unsupported proof attempt, not a false mathematical statement.

### 10. Complete public read-success discharge (`MlKem.ScheduleReadProof`)

Thirty-two new equalities establish:

- safety preservation for selector append/projection, take/drop, interleave,
  chunk reordering and reversal;
- checked coefficient selector coupling for all eight Level constructors,
  and checked forward/inverse root selector coupling to safe table slices;
- shape-based selector success for each stage;
- actual forward/inverse butterfly read traces using safety quantified over
  every length-256 list, reapplied after each checked length-preserving update;
- pass and stage read success through actual worker outputs and root progress;
- arbitrary Level-schedule read success through actual stage outputs;
- public `ntt_reads_success` and `inv_ntt_reads_success`, requiring only a
  checked entry length-256 equality and using actual `zetas()` with its proved
  length, not the snapshot;
- checked coefficient/root fallback-output equality at pass/stage scope,
  including stage instances with only coefficient/root shape premises.

No read-success or selector-membership premise remains at the two public
read-success entry theorems. The higher-order safety premise used internally
is an ordinary dependent function returning checked equality evidence, not
a Boolean reflection token. It prevents incorrectly carrying evidence about
one coefficient list across a mutation.

Proof-side definitions are in `MlKem.ScheduleRead`; runtime code is unchanged.
The result is about successful reads along complete actual dataflow, not a
compiler-enforced access-effect system, generic native range reflection,
arithmetic correctness, root-value correctness or NTT/KEM functional correctness.
Tests explicitly show that incorrect root values of the correct shape can
still satisfy read-success.

Whole-transform fallback-output equality was also explored. Generic pass/stage
proofs passed, but the complete output induction exceeded 4 GiB or 120 seconds,
including function-transport and genuine equality-wrapper variants. Those
experiments remain excluded and were not weakened, admitted or counted.
The public read-success result itself passed all gates; only the additional
whole-output conversion remains a normalization task.

### 11. Kernel-replayable `.cureproof` export and verification

In `../cure-lang`, `Cure.Project.Proof` and `Cure.Project.Proof.Verifier` now
export and replay `:kernel_proof` certificates:

- `Cure.Project.Proof.collect/1` checks every `lib/**/*.cure` file without
  suppressing compile errors, fixes `deposit/1` so multiple certificates are
  accumulated rather than clobbered, and exports a `:kernel_proof` certificate
  for every `proof` container (`MlKem.ButterflyProof`, `MlKem.NttProof`,
  `MlKem.NttRootProof`, `MlKem.NttAccessProof`, `MlKem.LookupProof`,
  `MlKem.ArithmeticProof`, `MlKem.LookupDomainProof`,
  `MlKem.PointwiseRefinementProof`, `MlKem.NttRefinementProof`,
  `MlKem.ScheduleReadProof`).
- `Cure.Project.Proof.Verifier.verify_one/2` replays every theorem in a
  `:kernel_proof` certificate directly through `Cure.Core.Kernel.check_def_type/2`
  and `Cure.Core.Kernel.check_def/2`, verifying owner matching, statement
  equality, absence of holes/externs, and totality certification.
- Strict artifact replay verifies all ten certificates (206 authored theorems
  across ten containers, plus generated equations) and fails closed on tampered
  bodies, statements, holes, missing definitions, or non-total proofs.
  The combined source-collection/replay command reached the 120-second deadline.
  Collection and artifact replay pass as separate guarded invocations; no
  timeout or proof rule was relaxed.

## What is not proved

These theorems establish stage schedules, bounds, totality of `MlKem.Ntt` and
`MlKem.ModQ.pow`, universal single-butterfly inverse algebra modulo `q`,
7-stage `128`-scaling/normalisation, all actual stage root-pair products, and
conditional NTT/product index-range/list-shape traces, generic lookup/default
relationships, successful native lookup/reconstruction on the enumerated
256/128 domains, actual pointwise-worker default refinement with full-product
transport, conditional forward/inverse butterfly-worker/root refinement,
complete public-schedule read success, and
the concrete arithmetic bridges above.
They do **not** yet establish:

- end-to-end 256-point `inv_ntt_normalised(ntt(f)) = f` or `poly_mul`
  equivalence to schoolbook multiplication in `Z_q[x]/(x^256 + 1)`;
- checked whole-transform fallback-output equality (public read-success
  discharge itself is now complete);
- the general implication from arbitrary native numeric bounds to successful
  lookup/membership beyond those fixed-domain theorems, or
  public dependent input-safety signatures beyond the stated trace invariants;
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
    python3 scripts/cure_bounded.py check lib/lookup_proof.cure
    python3 scripts/cure_bounded.py check lib/arithmetic_proof.cure
    python3 scripts/cure_bounded.py check lib/modq_bridge.cure
    python3 scripts/cure_bounded.py check lib/lookup_domain_proof.cure
    python3 scripts/cure_bounded.py check lib/pointwise_refinement_proof.cure
    python3 scripts/cure_bounded.py check lib/ntt_refinement_proof.cure
    python3 scripts/cure_bounded.py check lib/schedule_read_proof.cure
    python3 scripts/cure_bounded.py --compile-part core
    python3 scripts/cure_bounded.py --compile-part domain
    python3 scripts/cure_bounded.py --compile-part refinement
    python3 scripts/cure_bounded.py --compile-part schedule
    python3 scripts/cure_bounded.py --test-core
    python3 scripts/cure_bounded.py --export-proofs core
    python3 scripts/cure_bounded.py --export-proofs domain
    python3 scripts/cure_bounded.py --export-proofs refinement
    python3 scripts/cure_bounded.py --export-proofs schedule
    python3 scripts/cure_bounded.py verify _build/proofs/SNAPSHOT/ --strict
    python3 scripts/cure_bounded.py fmt --check
    python3 -B scripts/test_cure_bounded.py

The runner uses a systemd user scope with `MemoryMax=4G`, `MemorySwapMax=0`,
`timeout`, and an independent 120-second process-group watchdog. One BEAM
scheduler serializes independent compiler component checks inside that budget.
`--self-test` exercises the independent watchdog with a SIGTERM-ignoring process;
its expected timeout status is 124.

Replace `SNAPSHOT` with the shared source-snapshot directory printed by all exporters.
This mode uses the sibling compiler's development BEAMs and existing
`Cure.Project.Proof.collect/1` and serialization APIs. It retains every library
source check, writes only after successful collection, and does not invoke
Mix's compilation alias. The four source partitions together cover every library
file. The runtime snapshot retains every runtime source and test; only the
four separately checked, doctest-free proof containers are absent from that
runtime build. Receipts and content hashes reject snapshot modifications or
injected sources. Replay remains the unchanged Cure strict verifier.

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

The pointwise/pipeline continuation checks the expanded 36-theorem access
container in 10.33 seconds at 477,904 KiB. Whole-library compilation passed in
74.89 seconds at 1,315,948 KiB, and all four certificates replayed strictly in
77.41 seconds at 578,564 KiB. All 215 runtime/doctests passed in 89.43 seconds at
1,306,908 KiB. Eighteen new tests include 36 complete pointwise-output
comparisons against the original inline formula across lengths
0/1/2/255/256/257 on both sides, the first pair's `[139, 10]` order, counter and
shape failures, zero pairs, valid full product traces, noncanonical
coefficients, and a zero operand. False pair overflow, forged right-input
length evidence for pointwise/product traces, and swapped output order all
failed with E093. The continuation required no compiler/kernel changes and
retained the same proof guards.

The lookup/arithmetic follow-up passes whole-library canonical compilation in
96.14 seconds at 1,447,932 KiB. Source-checked export collects all six
certificates in 107.30 seconds at 910,628 KiB; strict replay of that fresh
artifact passes in a separate VM in 23.84 seconds at 755,980 KiB. The combined
collection/replay command timed out at 120 seconds and is not a passing gate.
All 232 runtime/doctests pass in 114.42 seconds at 1,448,788 KiB.
Seventeen new runtime tests include 165 list/index/default combinations,
String/Bool/nested-list elements, missing/present default values, signed and
bignum indices, structural constants, and normalization/residue arithmetic.
Forged Some/None evidence, an incorrect quotient product, and a false residue
target all fail with E093. A separate true open primitive identity is also
rejected when incorrectly offered as reflexivity; this records a missing law,
not a false mathematical statement.

Excluded direct concrete equality/congruence composition first hit 4 GiB or
the 120-second deadline. Generic checked equality-composition, symmetry, and
witness-construction helpers avoid forcing the products during specialization.
The final arithmetic container checks in 22.61 seconds at 894,384 KiB and the
complete concrete bridge in 23.06 seconds at 896,600 KiB. A named extraction
wrapper resolves source/canonical polymorphic-argument elaboration differences;
both paths and artifact replay now pass. A temporary stdlib annotation
experiment was fully reverted. The normal companion compiler rebuild passes
with all 92 standard/trusted modules up to date; its source working tree is clean.

The fixed-domain continuation adds 23 source equalities, bringing the total to
137 in seven containers. Full-library monolithic compilation reached its
120-second deadline and is not reported as passing. Canonical compilation of
the complete core partition passed in 92.08 seconds at 1,376,232 KiB; the final
domain/dependency partition passed in 43.30 seconds at 1,019,980 KiB. These
24-source and 5-source inputs jointly cover all 25 library sources.

Source collection from matching immutable snapshots passed in 102.56 seconds
at 908,008 KiB for the six core certificates and 30.06 seconds at 516,888 KiB
for the new domain certificate. Only the duplicate LookupProof certificate
from the domain dependency closure is omitted; that source is still checked.
Strict replay verified all seven in 31.93 seconds at 759,988 KiB. The source
snapshot is `3b1fefe85254ea2df9e3d91c619cdbad4400e8817a5d9cfb7fcfe22598ed56f8`.
The final library's digest was checked against that replayed snapshot.

The unchanged Cure test runner passed all 246 runtime/doctests on the matching
runtime-source snapshot in 111.39 seconds at 1,488,252 KiB, including 14 new
lookup-domain tests. Eight file-only Python regressions verify partition
coverage, matching snapshot identity, byte-preserving copies, rejection of
modified/injected sources, inclusion of every test, dependency completeness,
proof-only exclusion, and refusal to skip proof-container doctests.

False length evidence and a shifted native selector domain are rejected with
E093. A direct false claim that native index 256 succeeds on a concrete
256-element zero list is also rejected with E093. Larger function-table
overrun-comparison probes exceeded the deadline; those timeouts were not
counted as dependent rejection successes. Excluded probes now live under
`_build/probes/domain/` so source discovery does not recursively include
validation snapshot copies. No runtime algorithms or compiler/kernel sources
changed, and all proof limits remain 4 GiB/120 seconds with zero swap.

The actual-worker continuation adds nine equalities, bringing the total to
146 across eight containers. Canonical core compilation passed in 10.29 seconds
at 963,244 KiB, reusing the unchanged verified modules and compiling the new
reference model. The extended 14-source domain closure passed in 30.48 seconds
at 1,206,236 KiB. The 25-source core and 14-source domain partitions cover every
one of the 27 library sources.

Core collection exported six certificates in 110.08 seconds at 908,952 KiB.
Domain collection checked its entire dependency closure and exported the two
intended owners in 83.53 seconds at 516,284 KiB. Duplicate core certificate
owners were omitted, not their source checks. All eight strictly replayed
in a fresh process in 35.69 seconds at 755,584 KiB. The matching source snapshot
is `8ca9bc8aa480181dac89434cfc427dc06707d71ef5632d468bb2b5faf4f09a03`.

The first cold runtime run hit 120 seconds after successful canonical library
publication and is not a passing gate. The unchanged complete suite passed on
retry using that verified generation: 259 runtime/doctests, zero failures,
36.89 seconds at 878,220 KiB. Thirteen new tests include five independent
default vectors, 36 zero-default comparisons over both inputs' lengths
0/1/2/255/256/257, all four missing-read fallback slots, an odd short input,
unchanged pair output order, selector order, and full-product comparisons.

Forged right-input length, forged successful-read evidence, and an
unconditional malformed-input equality all reached dependent checking and were
rejected with E093. All eight file-only snapshot tests pass, including both
proof-only exclusion checks. The independent watchdog and original resource
limits remain unchanged. The user's compiler-format commit is `3f53f2682`;
this continuation made no compiler changes or commits. ML-KEM continuation
changes were still uncommitted at the start of this pass and remain so.

The separately authorized cold benchmark used 16 GiB/300 seconds, zero swap
and one scheduler. It copied every then-current library/proof/test source to a
unique project with no `_build` cache, while retaining the prebuilt compiler,
stdlib and OS caches. The full unpartitioned suite passed all 259 tests in
168.18 seconds at 1,551,192 KiB (about 1.48 GiB), status zero. All 27 library
sources had canonical interfaces published and the log contains no compiler
error diagnostics. Inputs, log and JSON result are in
`_build/benchmarks/cold-45d7215f222448d3a2f388eeaa388931/`.
The result was reported before beginning the following continuation. Its
observed limitation was time, not a 4 GiB memory shortage. Only the explicit
`--cold-test-benchmark` mode raises limits; normal guards remain 4 GiB/120 seconds.

The forward/inverse continuation adds 28 equalities, bringing the total to
174 across nine containers. Canonical refinement compilation passed in
50.71 seconds at 1,132,948 KiB; core/domain validation passed in 10.68/6.08
seconds using unchanged verified artifacts while compiling the new reference
model. The 26-source core, 14-source domain and 11-source refinement closures
jointly cover all 29 library sources.

Source collection passed separately: core six certificates in 109.86 seconds
at 895,844 KiB; domain two in 83.18 seconds at 550,976 KiB; refinement one in
62.55 seconds at 515,780 KiB. Dependency sources were checked even where their
duplicate certificate owners were not exported. All nine strictly replayed
in a fresh process in 34.55 seconds at 762,064 KiB. The library source snapshot
is `8f502034e4cec1a1550679323e36977e3ed5d62d00d06e4f76b661a74ebd8141`.

The new cold normal-limit runtime attempt timed out at 120 seconds after
canonical publication and is not counted as passing. The unchanged complete
suite then passed with that verified cache: 283 runtime/doctests, zero failures,
31.33 seconds at 1,078,804 KiB. Twenty-four new tests cover both directions,
actual-state read traces, complete butterfly workers, root/coefficient changes
together, boundary slots, low/high missing-read counterexamples, overlapping
update order, zero fuel and 24 zero-default comparisons across six shapes and
four direction/index configurations. Nine file-only boundary tests pass.

Forged successful-read traces, false selector membership and unconditional
malformed fallback equality are rejected with E093. The unsupported primitive
predecessor reflexivity probe is recorded separately from those false claims.
No primitive law, trusted rule, runtime algorithm, compiler source or commit
was added by this continuation.

The public-read continuation adds 32 equalities, bringing the total to 206
across ten containers. Canonical schedule-closure compilation passed in
82.46 seconds at 1,446,332 KiB. Core/domain/refinement validation passed in
14.40/6.08/4.63 seconds, reusing unchanged verified artifacts and compiling the
new model. The 27/14/11/16-source closures jointly cover all 31 library sources.

Repeated source collection over every dependency owner in the schedule
partition timed out at 120 seconds and is not a passing gate. The optimized
schedule export checks its proof AST kind/name, uses the exact public
`Cure.Compiler.check_source/2` API used by normal collection (with standard
dependency validation), rejects missing/extern/hole bodies, and requires every
authored root theorem to be present. It emits the unchanged `:kernel_proof`
schema containing the checked environment; no type/body is rewritten.
Canonical validation covers the entire closure, and other source partitions
still check/export their own owners. This removes repeated collection, not
source validation or kernel replay.

Schedule-root export passed in 49.42 seconds at 475,028 KiB. Core exported six
certificates in 112.27 seconds at 903,860 KiB; domain two in 83.43 seconds at
540,088 KiB; refinement one in 60.65 seconds at 430,656 KiB. All ten strictly
replayed in one fresh process in 41.60 seconds at 765,980 KiB. The final source
snapshot is `44feaf599c22b757861099b077820278d69378a8063915d5470395af2569ebea`.

The cold normal-limit runtime attempt again reached 120 seconds after
canonical publication and is not reported as passing. The unchanged complete
suite then passed using that verified cache: 303 runtime/doctests, zero
failures, 33.78 seconds at 1,048,656 KiB. Twenty new runtime functions cover
both public schedules, all stage selector orders, both root directions,
repeated schedules, actual block/stage outputs, pass/stage defaults, malformed
entry/root shapes and root-value/read-success separation. All nine file-only
boundary tests pass with all four partitions/proof exclusions.

Forged public shape, wrong root cursor and a false all-shapes safety callback
are rejected with E093. Whole-output induction probes failed by timeout/OOM
and remain outside admitted sources. No primitive law, trusted rule,
function-extensionality assumption, runtime algorithm, compiler change,
commit or push was introduced.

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
