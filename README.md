# cure-ml-kem

**Version 0.3.0.** An ML-KEM implementation written in
[Cure](https://github.com/cure-lang/cure-lang), with kernel-checked proofs
of selected NTT properties and a runtime conformance-test suite.

ML-KEM is the Module-Lattice-Based Key-Encapsulation Mechanism standardised
in NIST FIPS 203, derived from CRYSTALS-Kyber. This library implements
ML-KEM-512, ML-KEM-768, and ML-KEM-1024 over `Z_3329[x]/(x^256 + 1)`.
The bundled official ACVP vectors reproduce ciphertexts, shared secrets,
and decapsulation results for all three parameter sets.

**This is not a fully verified ML-KEM implementation or a cryptographic
security certification.** The proofs cover schedules, bounds, list shapes,
termination, the generated root table, conditional access traces,
lookup and worker fallback refinement, complete public-schedule read success,
concrete `ModQ` congruence bridges, and butterfly algebra; they do not yet
connect all of those results into an end-to-end theorem for the executable KEM.
No constant-time or side-channel-resistance guarantee is made.

See [CHANGELOG.md](CHANGELOG.md) for release history and
[ASSESSMENT.md](ASSESSMENT.md) for the detailed proof inventory.

## Building and testing

### Requirements

- The Cure compiler and its matching standard library. The current
  development baseline is Cure **0.38.0 with the arithmetic/proof support
  for issue #98 and kernel-replayable certificate export**. A compiler
  reporting `0.38.0` but predating those changes is not sufficient.
  The verified proof checkpoint uses companion compiler commit
  `b294de415` or a compatible later revision, including head-first proof
  solving and checked shallow defining equations. Certificate export was
  introduced at `61cced43e`; that earlier commit alone does not include
  the normalization fixes needed for the current proof budget.
- Erlang/OTP with working `:crypto` support for SHA3-256, SHA3-512,
  SHAKE128, SHAKE256, `crypto:hash_xof/3`, and `crypto:strong_rand_bytes/1`.
- Elixir and Mix when building Cure itself; Cure's compiler project
  requires Elixir 1.18 or later in the 1.x series. The development
  environment used here is Elixir 1.20.4 on Erlang/OTP 29.

This repository is a **dual-manifest Cure + Mix library**: `Cure.toml` drives
the Cure CLI and proof verification (with runtime sources in `lib/` and formal
proofs in `proofs/`), while `mix.exs` packages the library for Hex.pm and
Elixir/Mix consumers via [`mix_cure`](https://hex.pm/packages/mix_cure).

### Installing in an Elixir / Mix project

Add `cure_ml_kem` to your `mix.exs` dependencies:

```elixir
def deps do
  [
    {:cure_ml_kem, "~> 0.3"}
  ]
end
```

By default, `mix_cure` compiles Cure sources using the standalone `cure`
executable on `PATH` (or `CURE_BIN` / `$CURE_HOME/cure`). Preload the Cure
standard library once when your application starts (and in
`test/test_helper.exs`):

```elixir
MixCure.ensure_stdlib!()
```

Then use the `CureMlKem` Elixir facade:

```elixir
{ek, dk} = CureMlKem.keygen(:ml_kem_768)
{shared_secret, ciphertext} = CureMlKem.encapsulate(ek, :ml_kem_768)
^shared_secret = CureMlKem.decapsulate(dk, ciphertext, :ml_kem_768)
```

### Build the companion compiler

With `cure-lang` and `cure-ml-kem` checked out as siblings, start in this
repository:

```bash
cd ../cure-lang
mix deps.get
mix compile
cd ../cure-ml-kem
../cure-lang/cure version
```

`mix compile` builds the compiler, bundles its standard library, and
generates the `cure` executable. Use that executable consistently rather
than an older `cure` elsewhere on `PATH`. Alternatively, add the compiler
checkout to `PATH` and use `cure` in place of `../cure-lang/cure`.

### Compile and verify the library

Run from the directory containing `Cure.toml`:

The guard uses a 4 GiB, zero-swap systemd scope, a 120-second independent
process-group watchdog, and one BEAM scheduler. It prevents a failed proof
from exhausting host RAM or leaving the observed stuck checker running.
Use the guarded commands below while extending these proofs.

```bash
# Canonically compile every library source in resource-bounded partitions.
python3 scripts/cure_bounded.py --compile-part core
python3 scripts/cure_bounded.py --compile-part domain
python3 scripts/cure_bounded.py --compile-part refinement
python3 scripts/cure_bounded.py --compile-part schedule

# Check the proof statements and their implementations without emitting BEAM.
python3 scripts/cure_bounded.py check proofs/ntt_proof.cure
python3 scripts/cure_bounded.py check proofs/butterfly_proof.cure
python3 scripts/cure_bounded.py check proofs/ntt_root_proof.cure
python3 scripts/cure_bounded.py check proofs/ntt_access_proof.cure
python3 scripts/cure_bounded.py check proofs/lookup_proof.cure
python3 scripts/cure_bounded.py check proofs/arithmetic_proof.cure
python3 scripts/cure_bounded.py check proofs/modq_bridge.cure
python3 scripts/cure_bounded.py check proofs/lookup_domain_proof.cure
python3 scripts/cure_bounded.py check proofs/pointwise_refinement_proof.cure
python3 scripts/cure_bounded.py check proofs/ntt_refinement_proof.cure
python3 scripts/cure_bounded.py check proofs/schedule_read_proof.cure

# Execute every runtime test and available doctest on a matching source snapshot.
python3 scripts/cure_bounded.py --test-core

# Collect every part, then strictly replay all ten certificates.
# Replace SNAPSHOT with the shared directory printed by the exporters.
python3 scripts/cure_bounded.py --export-proofs core
python3 scripts/cure_bounded.py --export-proofs domain
python3 scripts/cure_bounded.py --export-proofs refinement
python3 scripts/cure_bounded.py --export-proofs schedule
python3 scripts/cure_bounded.py verify _build/proofs/SNAPSHOT/ --strict

# Check Cure source formatting without changing it.
python3 scripts/cure_bounded.py fmt --check

# File-only regression tests for validation partition/snapshot integrity.
python3 -B scripts/test_cure_bounded.py
```

The normal project BEAM output is under `_build/cure/project/ebin/`; the
partitioned builds above use `_build/validation/core/ebin/`,
`_build/validation/domain/ebin/`, `_build/validation/refinement/ebin/`, and
`_build/validation/schedule/ebin/`.
A monolithic library build exceeded the
120-second guard and is not reported as passing.
The first cold runtime-suite attempt also reached the deadline after publishing
its canonical library generation. The complete suite passed on retry using
that verified, unchanged generation; the cold attempt is not a passing result.
Compilation follows Cure's checked pipeline: source parsing, dependent
elaboration, kernel validation, proof/erased-argument erasure, and BEAM
emission. `[compiler] type_check = true` makes the project intent explicit;
the current dependent compiler does not provide an unchecked bypass.

To format source, use `python3 scripts/cure_bounded.py fmt`. To generate API
documentation, use `python3 scripts/cure_bounded.py doc lib/`.

## Usage

The randomised entry points draw 32-byte seeds from OTP's CSPRNG:

```cure
mod MlKemExample
  use MlKem

  fn agrees() -> Bool =
    let p = params768()
    let keys = keygen(p)
    let enc = encapsulate(keys.1, p)
    let recovered = decapsulate(keys.2, enc.2, p)
    same_bytes?(recovered, enc.1)
```

- `keygen(p)` returns `(encapsulation_key, decapsulation_key)`.
- `encapsulate(ek, p)` returns `(shared_secret, ciphertext)`.
- `decapsulate(dk, ciphertext, p)` returns a shared secret.
- `keygen_from(d, z, p)` takes two explicit 32-byte seeds.
- `encapsulate_from(ek, m, p)` takes an explicit 32-byte message seed.

The `_from` functions are deterministic and are used by the vector tests.
Key, ciphertext, and seed sizes are caller obligations, not dependent
length guarantees established by the current public `Binary` signatures.

### Parameter sets

Sizes below are bytes; `k`, `eta1`, `eta2`, `du`, and `dv` are FIPS 203
parameters. Every parameter set produces a 32-byte shared secret.

| Set | k | eta1 | eta2 | du | dv | Encapsulation key | Decapsulation key | Ciphertext |
|---|---|---|---|---|---|---|---|---|
| ML-KEM-512 | 2 | 3 | 2 | 10 | 4 | 800 | 1632 | 768 |
| ML-KEM-768 | 3 | 2 | 2 | 10 | 4 | 1184 | 2400 | 1088 |
| ML-KEM-1024 | 4 | 2 | 2 | 11 | 5 | 1568 | 3168 | 1568 |

## Implementation and layout

The algorithms are written in Cure and compile to BEAM. There is no
foreign ML-KEM or NTT implementation hidden behind a NIF. Byte operations
use the standard library and Cure's kernel-computable integer bitwise
operators (which compile to Erlang BIFs); hash/XOF primitives and random
bytes are delegated to OTP `:crypto`.

| Source | Module | Responsibility |
|---|---|---|
| `lib/bits.cure` | `MlKem.Bits` | Byte packing and bit/word operations |
| `lib/modq.cure` | `MlKem.ModQ` | Arithmetic modulo 3329, exponentiation, compression |
| `lib/ntt.cure` | `MlKem.Ntt` | Forward/inverse NTT and quadratic-pair multiplication |
| `lib/ntt_stages.cure` | `MlKem.NttStages` | Shared inductive schedules and bounds predicates |
| `lib/ntt_proof.cure` | `MlKem.NttProof` | Schedule, bounds, and zero-list length proofs |
| `lib/ntt_roots.cure` | `MlKem.NttRoots` | Structural root-slice predicates and checked-table snapshot |
| `lib/ntt_root_proof.cure` | `MlKem.NttRootProof` | Generated-table equality and all 127 stage root-pair products |
| `lib/ntt_indices.cure` | `MlKem.NttIndices` | Shared executable index/cursor arithmetic and structural counter checks |
| `lib/ntt_access.cure` | `MlKem.NttAccess` | Value-aware conditional index-range/list-shape traces |
| `lib/ntt_access_proof.cure` | `MlKem.NttAccessProof` | Conditional NTT, pointwise, and multiplication-pipeline trace invariants |
| `lib/butterfly_model.cure` | `MlKem.ButterflyModel` | Inductive integer algebra and modular congruence proofs |
| `lib/butterfly_proof.cure` | `MlKem.ButterflyProof` | Exported butterfly and concrete arithmetic equalities |
| `lib/lookup_model.cure`, `lib/lookup_proof.cure` | `MlKem.LookupModel`, `MlKem.LookupProof` | Polymorphic native-index lookup/default refinement |
| `lib/lookup_domain.cure`, `lib/lookup_domain_proof.cure` | `MlKem.LookupDomain`, `MlKem.LookupDomainProof` | Native lookup success, default independence, and reconstruction for fixed ML-KEM domains |
| `lib/pointwise_refinement.cure`, `lib/pointwise_refinement_proof.cure` | `MlKem.PointwiseRefinement`, `MlKem.PointwiseRefinementProof` | Actual pair-worker fallback independence and transport through polynomial multiplication |
| `lib/ntt_refinement.cure`, `lib/ntt_refinement_proof.cure` | `MlKem.NttRefinement`, `MlKem.NttRefinementProof` | Checked lookup membership and conditional actual forward/inverse butterfly-worker fallback refinement |
| `lib/schedule_read.cure`, `lib/schedule_read_proof.cure` | `MlKem.ScheduleRead`, `MlKem.ScheduleReadProof` | Complete public-schedule read success from entry shape, plus checked pass/stage fallback equality |
| `lib/arithmetic_model.cure`, `lib/arithmetic_proof.cure` | `MlKem.ArithmeticModel`, `MlKem.ArithmeticProof` | Structural arithmetic transport and concrete quotient certificates |
| `lib/modq_bridge.cure` | `MlKem.ModQBridge` | Concrete primitive/ModQ congruence bridges and model normalization |
| `lib/poly.cure` | `MlKem.Poly` | Polynomial/vector operations and byte encoding |
| `lib/sample.cure` | `MlKem.Sample` | Hash/XOF wrappers, rejection sampling, CBD sampling |
| `lib/kpke.cure` | `MlKem.Kpke` | K-PKE key generation, encryption, and decryption |
| `lib/mlkem.cure` | `MlKem` | KEM API and implicit rejection |
| `lib/vectors.cure` | `MlKem.Vectors` | Embedded NIST ACVP data |
| `lib/demo.cure` | `MlKem.Demo` | Runnable demonstration |
| `test/` | `Std.Test` suites | Runtime regression and reference-vector checks |
| `scripts/` | Bounded validation tooling | Resource-bounded partitioned builds, proof export, and snapshot-integrity tests |

Important implementation choices:

- **Explicit reduction.** `%` is signed, truncating remainder:
  `-1 % 3329 == -1`. `MlKem.ModQ.mod_q` corrects negative remainders into
  `[0, 3329)`. Explicit `use MlKem.ModQ` imports select modular
  `add`/`sub`/`mul`, not the ambient integer helpers.
- **Shared stage schedules.** `forward()` walks lengths
  `128, 64, 32, 16, 8, 4, 2`; `backward()` reverses that order. The runtime
  drivers use the same stage tables that the schedule proofs inspect.
- **Unnormalised inverse.** This library's `inv_ntt` omits the final
  `128^-1` factor. `MlKem.Kpke.inv_ntt_normalised` applies that factor, and
  `MlKem.Ntt.poly_mul` also normalises with `3303 = 128^-1 mod 3329`.
  FIPS 203's complete inverse algorithm includes the final scaling.
- **Quadratic pairs.** NTT-domain multiplication operates on 128 pairs
  modulo `x^2 - gamma_i`; it is not a plain 256-element pointwise product.
- **Matrix ordering.** Matrix generation uses
  `A_hat[i][j] = SampleNTT(XOF(rho, j, i))`, with transposed index bytes.
- **Implicit rejection.** A ciphertext that fails re-encryption comparison
  selects `J(z || ciphertext)` rather than the candidate shared secret.
  This behaviour is tested; it is not a timing or arbitrary-input-safety
  proof.

## What is proved

There are **206 authored equality theorems in ten `proof` containers**:
41 in `MlKem.NttProof`, 11 in `MlKem.ButterflyProof`, 3 in
`MlKem.NttRootProof`, 36 in `MlKem.NttAccessProof`, 5 in
`MlKem.LookupProof`, 18 in `MlKem.ArithmeticProof`, 23 in
`MlKem.LookupDomainProof`, 9 in `MlKem.PointwiseRefinementProof`, 28 in
`MlKem.NttRefinementProof`, and 32 in `MlKem.ScheduleReadProof`.
Additional checked ring and `CongMod` lemmas live in the ordinary
`MlKem.ButterflyModel`, `MlKem.ArithmeticModel`, and `MlKem.ModQBridge`
modules; they are not included in that count.

### Schedules, bounds, and coefficient-list lengths

`MlKem.NttProof` establishes:

- `forward_seven` and `backward_seven`: the concrete schedules each have
  seven stages.
- `stages_done_empty`, `stages_l2`, and `stages_l128`: stage-count
  defining equations.
- `inverse_index`: `inverse_k(l) = 2 * forward_k(l) - 1`, including the
  terminal constructor's sentinel values.
- `stage_coverage`: each nonterminal stage's table satisfies
  `blocks(l) * (2 * len(l)) == 256`.
- `forward_k_in_bounds`, `inverse_k_in_bounds`, and
  `inverse_range_matches_forward`: the table-defined root-index intervals
  lie within `[1, 127]`, and forward/inverse stages describe the same
  interval in opposite directions. `Done` is handled as a no-work case.
- `zeros_nat_length` and `zero_poly_length`: a structurally constructed
  zero list has its requested `Nat` length, including the 256-element zero
  polynomial.
- Universal length preservation for coefficient updates, scaling, every
  forward/inverse NTT worker, and the public forward/inverse transforms.
- Both root tables have 128 entries; pair multiplication produces two
  coefficients per pair and the public pointwise operation produces 256.
- `poly_mul_length`: the complete multiplication pipeline produces 256
  coefficients for arbitrary input lists. This does not establish the
  polynomial product's values or the validity of every input access.
- Polynomial addition/subtraction preserve a common input length, with
  an explicit equality-of-lengths premise.
- Structural block fuel agrees with the integer stage table at every level;
  structural butterfly fuel agrees at every nonterminal level.
- Both terminal stage functions are proved to be no-ops for arbitrary inputs
  and root lists. Two supporting function-equality transport lemmas keep the
  public wrapper-length proofs independent of transform evaluation.

Those original bounds theorems concern the stage tables and their predicates.
Separate conditional worker/schedule trace results are described below.

### Conditional NTT and multiplication access invariants

`MlKem.NttAccessProof` checks the full forward/inverse counter recurrences,
shared with the runtime through explicit index/cursor helpers. Functional
formula and one-step equations connect the actual butterfly/block functions
to the access predicates. Length preservation carries the input shape through
actual worker and stage outputs.

The stage/schedule theorems require coefficient length **256** and root-table
length **128**. `ntt_accesses_bounded` and `inv_ntt_accesses_bounded` use the
actual schedules and generated root table, leaving only the coefficient-length
proof as an explicit premise.

The pointwise extension checks all 128 pairs using shared `2*i`, `2*i+1`, and
successor helpers, with a checked actual-worker formula and output order.
`pointwise_entry_accesses_bounded` requires both input lengths to be 256.
`poly_mul_accesses_bounded` carries the same two premises across both actual
forward-transform outputs, pointwise multiplication, and inverse-transform
input. Scaling is structural traversal and introduces no numeric-index access.

These are conditional **index-range/list-shape trace invariants**. They do not
add dependent guards to public APIs or establish a compiler access-effect system.
The separate generic lookup refinement below does not yet connect these numeric
bounds to successful lookup evidence. Malformed-input guarantees,
universal arithmetic refinement, and functional NTT/product correctness remain
separate obligations.

### Generic lookup/default refinement

`MlKem.LookupProof.nth_is_at_default` proves, for every `t: Type`, list,
native integer index, and default, that `Std.List.nth` equals extracting
`Std.List.at` with that default. `lookup_default` is a named wrapper of
`Std.Option.unwrap`, not a replacement lookup implementation. Structural list
induction follows the same index-zero test and decrement in both actual functions.

`nth_of_some` returns the selected value from a checked `at = Some(value)`
premise; `nth_of_none` returns the default from a checked `at = None()` premise.
`nth_default_independent` proves that successful lookup does not depend on the
default. One Boolean branch lemma supports the induction.

This proves the generic lookup/default relationship, including negative and
past-end indices, but does not itself prove that a native numeric range
predicate implies `Some`. No runtime Boolean token supplies the premises.

### Successful native lookups over fixed ML-KEM domains

`MlKem.LookupDomainProof` checks function tables containing the actual
`Std.List.at` operations at native indices 0–255 and 0–127. Definitional
function-table equality connects them to structural natural-index selectors;
no function-extensionality axiom is used. The tables are proof-side helpers,
not replacements for the running NTT's lookups.

For any coefficient list with a checked length-256 premise, every operation in
the coefficient table returns `Some`. The analogous theorem holds for any
length-128 root list, including the unused root-zero slot. Natural-bound
induction supplies the successful-lookup evidence, not a runtime test.

The same container proves that reading all those positions with the actual
`Std.List.nth`, in order, reconstructs the entire original list for **any**
default. Two corollaries make default independence explicit.

This closes successful lookup and reconstruction for these enumerated domains.
It does not yet eliminate an arbitrary native Boolean range premise into
index equality/membership evidence, attach dependent guards to public APIs,
or certify the whole NTT's operational access effects.

### Actual pointwise-worker fallback independence

`MlKem.PointwiseRefinementProof` connects successful native reads to the actual
`pointwise_pairs` worker, using its checked constructor equation. For two inputs
with checked length-256 premises, its result equals a proof-side reference worker
with **four independently chosen lookup defaults**. The coefficient formula,
output order, `gamma` calls, cursor helpers, and fuel are preserved; runtime
implementation code is unchanged.

The selector schedule is checked equal to the actual 0–255 native lookup table.
Successful-read evidence feeds a structural worker induction, not a runtime
Boolean token. `zero_defaults_match` additionally proves reference faithfulness
with the original zero defaults for arbitrary inputs, indices and fuel,
including malformed lists.

`poly_mul_pointwise_defaults_unobservable` transports the pointwise-stage result
through the actual forward transforms, inverse transform and final scaling.
It changes **only pointwise-stage defaults**; forward/inverse-worker defaults
remain untouched. Existing transform-length theorems supply the intermediate
shape evidence.

These are output equalities, not timing/allocation or access-effect guarantees.
Malformed-input counterexamples show that arbitrary defaults can change results
when the premises are discarded. No general primitive arithmetic refinement,
schoolbook multiplication equivalence, or end-to-end KEM theorem follows.

### Conditional forward/inverse worker refinement

`MlKem.NttRefinementProof` adds checked selector-membership elimination:
a natural table-position bound and equality to the selected native lookup
function imply actual lookup success. Coefficient/root versions use the
existing length-256/128 domain results. This does not infer membership from an
arbitrary primitive integer-range Boolean.

Both actual butterfly steps are proved equal to references with independently
chosen low/high defaults when their reads succeed. Structural worker proofs
then follow the **actual updated coefficient lists** at every recursive step.
Combined block theorems also vary the root-read default, using checked root
membership. Zero-default reference matching holds without shape/read premises,
even for malformed inputs.

Shape-backed instances cover the first/last L128 butterflies and root entries
1/127. These generic recursive-worker lemmas retain explicit read premises.
The separate complete-schedule result below discharges the actual public
forward/inverse read-success predicates from entry shape alone.

The references preserve the actual formulas and update order. These are output
equalities, not public input guards, operational effect or side-channel proofs.
Universal primitive arithmetic/remainder refinement and full NTT/KEM
correctness remain open.

### Complete public-schedule read success

`MlKem.ScheduleReadProof.ntt_reads_success` and `inv_ntt_reads_success` require
only a checked equality that the input coefficient list has length 256. They
prove that every coefficient/root lookup in the actual forward/inverse
schedules returns `Some`. The actual generated `zetas()` table is used, with
its existing checked length theorem.

The proof checks each concrete stage's coefficient selector order against a
safe chunk/interleave selection of the native 0–255 table. Forward root
selectors match checked slices of the native 0–127 table; inverse selectors
match their reversals. Generic selection lemmas preserve successful lookup.
Safety is quantified over **every** well-shaped coefficient list, so the proof
can reapply it after each actual length-preserving butterfly/block/stage
update instead of assuming one list's evidence survives mutation.

The same container proves pass/stage output equality with arbitrary low/high
coefficient and root defaults; stage instances need only coefficient/root
shapes. Whole-transform fallback-output equality was explored but exceeded
the normal timeout/memory budget and was **not** admitted. Read-success is
complete; that additional output theorem remains a separate normalization task.

These results are not a general native Boolean-range reflection theorem,
compiler access-effect system, arithmetic refinement, normalized NTT inverse,
schoolbook product equivalence, or KEM correctness proof. A table with incorrect
root values can still have successful reads; regression tests distinguish
those claims explicitly.

### Concrete primitive arithmetic/congruence bridges

`MlKem.ArithmeticProof` proves structural nonnegative arithmetic transport
between `Nat` and the inductive `Int` operations. It then checks
`multiply_int(3303, 128) = 422784` and
`multiply_int(3329, 127) = 422783`, yielding the explicit quotient-127 witness.
The concrete primitive multiplication is checked equal to the inductive
product, and the actual ModQ normalization product is checked to be one.

`MlKem.ModQBridge` uses these equalities to establish:

- `3303 * 128` is congruent to one in the inductive model and for that concrete
  primitive multiplication;
- actual `ModQ.mul(3303, 128)` is congruent to the inductive unreduced product;
- actual `mod_q(-1)` is congruent to `-1`, with quotient witness one;
- for arbitrary model integer `x`, multiplying `128*x` by `3303` recovers `x`
  modulo 3329, with no remaining inverse-factor premise.

The `CongMod` results are ordinary checked module functions, not extra
`Equivalent` entries in the inventory. These finite bridges do **not** establish
universal refinement of open primitive `+`, `*`, division, or signed remainder,
nor the normalized executable NTT round-trip.

### Butterfly algebra and modular congruence

The model uses total, inductively defined `add_int`, `multiply_int`, and
`negate` operations from `Std.Proof.IntOrder` / `Std.Int`, rather than
trying to prove open ring identities by evaluating primitive BEAM
arithmetic.

For arbitrary integers, its forward butterfly is
`(a + z*b, a - z*b)` and its inverse butterfly is
`(u + v, z_inv*(v - u))`. Checked equalities show that their composition
has upper output `2*a` and lower output `(-(z_inv*z))*(2*b)`.

`CongMod(q, x, y)` carries an integer witness `k` and a proof of
`x - y = q*k`. The model proves reflexivity, symmetry, transitivity, and
preservation under addition, negation, subtraction, and right
multiplication. Consequently:

- Given a proof that `z_inv*z` is congruent to `-1` modulo `q`, the
  model's inverse butterfly recovers `(2*a, 2*b)` modulo `q`.
- Given a proof that `inv_factor*scale_factor` is congruent to `1`,
  multiplying a scaled value by `inv_factor` recovers the original value
  modulo `q`.

The schedule-scaling theorems show that the model's `scale_stages`
performs seven doublings, equal to multiplication by 128. **They do not
prove that executing the full NTT and inverse NTT has that behaviour.**

The remaining `MlKem.ButterflyProof` equalities compute concrete runtime
arithmetic: reduction of 3329 and -1, modular addition/subtraction
wraparound, `128 * 3303 == 1 mod 3329`, and root-pair products for the
`L128` and `L64` levels. Those examples do not prove all root-pair
identities or the primitive/model equivalence for arbitrary inputs.

### Actual generated root table

`MlKem.NttRootProof.generated_root_table` proves that a literal snapshot equals
all 128 entries of the executable `zetas()` generator. The runtime NTT still
uses the generator, not the snapshot.

`snapshot_stage_root_pairs` proves all seven root slices have product `3328`
under primitive `MlKem.ModQ.mul`; `actual_stage_root_pairs` transports that
result to the generated table. Together the slices cover all 127 stage pairs,
not just the two illustrative literal identities above.

The checker uses the same structural `blocks_nat` counts as the executable
stages. This does not prove every runtime list access or
connect arbitrary primitive `ModQ` operations to inductive `CongMod`.

### Termination

The recursive workers in `MlKem.Ntt` and `MlKem.ModQ.pow` / `pow_bits`
carry checked `@total(true)` declarations. Stage recursion consumes
constructor-bound `Level` tails; table generation, block loops, butterfly
loops, pair multiplication, and zero construction consume decreasing
`Nat` structure or fuel.

The forward and inverse stage entry points use `len_nat(l)` and `blocks_nat(l)`
directly, without an `of_int` FFI cast. Their values agree with the stage tables
by checked constructor-wise proofs. `Done` has zero block fuel, so its zero
butterfly-fuel sentinel is unused even though `len(Done)` is two.
`Ntt.zeros(count)` and other APIs outside the stage path still use `of_int`.

Termination is distinct from functional correctness: a fuelled worker
can terminate without a theorem that its fuel implements the intended
mathematical operation. In particular, exponent reduction in `pow` uses
the fixed modulus's Fermat property; no universal exponentiation
correctness theorem is supplied here.

## How the proofs are checked

Cure treats `Equivalent(T, left, right)` as a propositional equality
type. A theorem supplies an inhabitant that the dependent kernel checks;
a passing runtime test or a reflexivity-shaped token cannot replace it.

The proofs use:

1. **Constructor case analysis and computation** for the finite stage
   tables. `@reducible` exposes definitions needed for computation across
   module boundaries.
2. **Structural induction and rewriting** for recursive results.
   `zeros_nat_length`, for example, matches on `Nat`; its successor branch
   rewrites with the recursively proved tail-length equality.
3. **Equality composition** through checked `trans`, `sym`, and congruence
   lemmas for the universal integer and butterfly identities. The ring
   lemmas reduce the argument to the inductive integer/natural operations.
4. **Explicit witnesses** for modular congruence and explicit root-pair or
   inverse-factor hypotheses for conditional theorems.
5. **Kernel computation via `simplify`** for closed modular identities and
   reducible schedule definitions.

For example, this complete proof checks the actual forward schedule:

```cure
proof MlKemScheduleExample
  use Std.Nat
  use Std.Equivalent
  use MlKem.NttStages

  fn seven() -> Equivalent(Nat, stages(forward()), S(S(S(S(S(S(S(Z())))))))) = proof chain
    stages(forward()) == S(S(S(S(S(S(S(Z())))))))
    because simplify
```

These source proofs do not invoke an SMT solver or assume the
cryptographic primitives are correct to establish the stated algebraic
equalities.

### Certificate collection and replay

With the companion compiler, `cure verify --strict` without a path checks
the library sources, collects ten `:kernel_proof` certificates, and replays
their listed theorem definitions through the kernel. That combined invocation
currently exceeds the 120-second guard; it is not reported as passing.
Use the `core`, `domain`, `refinement`, and `schedule` export phases, then verify
their shared printed directory with `--strict`, as shown above. Each phase
retains the original limits. Export calls existing compiler checking/serialization APIs,
requires the sibling compiler's `mix compile` development BEAMs, and writes a
content-addressed directory under `_build/proofs/`. It does not skip source
checks or kernel replay. The four source partitions together cover every
library source. The domain dependency closure also checks core proof owners,
but exports only `LookupDomainProof` and `PointwiseRefinementProof` to avoid
duplicating the core certificates. The refinement partition exports
`NttRefinementProof` and still checks all of its dependencies.
The schedule phase checks its intended proof root with the same public
`Cure.Compiler.check_source/2` API used by normal collection, including import
validation, then serializes the standard kernel-proof record. It checks proof
container kind, rejects missing/extern/hole bodies, and requires every authored
root theorem to be listed. This avoids repeatedly collecting dependency owners;
canonical validation, other source phases, and strict replay are not skipped.

The current export includes all 206 authored theorems and generated
defining-equation lemmas. Each certificate contains theorem statements and an
embedded Core environment. Replay checks theorem ownership, statement
agreement, completed proof bodies, totality, and kernel typing.

Ordinary `cure compile` does not leave a standalone `.cureproof` file in
the project root. Package construction includes collected certificates
by default; `cure publish --dry-run` exercises that packaging path without
uploading. To replay an existing package artifact, use:

```bash
python3 scripts/cure_bounded.py verify path/to/package.tar.gz --strict
# Or a directory containing exported .cureproof files:
python3 scripts/cure_bounded.py verify path/to/extracted-package/ --strict
```

Certificate replay rechecks the included theorems. It does not establish
the missing implementation-refinement theorems or certify the whole KEM.

`--test-core` uses the normal `cure test --doctests` runner on a
content-addressed snapshot containing **all runtime sources and all tests**.
Only the four separately compiled/collected/replayed proof containers are
excluded from that runtime build. The snapshot helper refuses any exclusion
if the file is not the expected proof container or contains doctests, and
rejects modified or injected snapshot sources. No test-name filter is applied.
Nine Python regressions cover this validation boundary, including a check that
cold benchmark snapshots contain every proof/test source and no project cache.

### Cold-test measurement

For the separately authorized 16 GiB/five-minute measurement, run
`python3 scripts/cure_bounded.py --cold-test-benchmark`. It creates a unique
empty-build project containing every library/proof/test source and runs the
normal full `test --doctests` command. It does not exclude proof containers.
Compiler/standard-library artifacts and OS file caches remain warm: “cold”
here means a cold project build, not a rebuilt compiler or flushed OS cache.

The measured pre-continuation suite passed **259/259 tests in 168.18 seconds**
at **1,551,192 KiB peak scope memory (about 1.48 GiB)**, with zero swap and one
scheduler, status zero. The exact cap was 16 GiB and the independent deadline
300 seconds. All 27 then-current library sources had canonical interfaces
published, with no compiler error diagnostics. The larger allowance is
benchmark-only; ordinary proof/test commands retain 4 GiB/120 seconds.
The log, input hashes and JSON result remain under
`_build/benchmarks/cold-45d7215f222448d3a2f388eeaa388931/`.

## Runtime tests and remaining proof gaps

The suite currently contains **303 runtime tests**:

- arithmetic, compression, and byte/polynomial encoding;
- published hash vectors, sampling, and deterministic behaviour;
- NTT round-trips, schoolbook negacyclic multiplication, `x^255 * x = -1`,
  and multiplication by the identity;
- K-PKE and ML-KEM round-trips for all three parameter sets;
- implicit rejection and comparisons against the bundled official NIST
  ACVP vectors;
- complete stage-length/root-index schedules, butterfly-model examples,
  and modular-versus-ambient arithmetic name resolution;
- out-of-range coefficient updates, unequal-length polynomial arithmetic,
  and all 127 stage root pairs in the actual generated table;
- generated-table/snapshot equality, corrupted and missing root rejection,
  and signed-bignum/negative-shift equivalence of the bitwise wrappers to
  native Erlang operations;
- structural versus former FFI-based stage fuel: every level, both directions,
  empty/short/exact/oversized coefficient lists, empty/short/full root lists,
  and terminal-stage no-op behavior;
- independent original inline-loop comparisons after index/step extraction,
  malformed single-step indices, counter edge failures, and valid/invalid
  stage and full-transform access traces;
- original inline pointwise-formula comparisons across both inputs' shapes,
  coefficient order, zero/noncanonical operands, and pointwise/full-product
  trace boundaries;
- 165 list/index/default combinations, several element types, negative/bignum
  indices, and concrete primitive/inductive normalization and residue values;
- native coefficient/root lookup success, exact reconstruction and default
  independence, missing boundary positions, oversized lists, and transformed
  or pointwise-produced coefficient lists;
- four independent pointwise defaults, 36 zero-default reference comparisons
  across input shapes, malformed-input default sensitivity in every slot, and
  transport through full polynomial multiplication;
- forward/inverse updated-state read traces and worker comparisons, low/high
  fallback counterexamples, overlapping-update order, zero fuel, checked
  selector boundaries, and combined root/coefficient default changes;
- complete public read success, all eight stage-selector cases, both root
  traversal orders, arbitrary/repeated schedules, root/shape failures, and
  pass/stage output equality under changed defaults.

The ACVP comparisons are regression evidence, not an exhaustive proof or
a claim of NIST validation.

The main remaining proof obligations are:

- the full 256-point normalised NTT round-trip and NTT multiplication's
  equivalence to schoolbook multiplication;
- the general implication from arbitrary native numeric bounds to successful
  lookup/membership evidence beyond the checked finite domains, and dependent
  public API guarantees beyond the conditional trace invariants;
- checked whole-transform fallback-output equality (read-success premise
  discharge itself is now complete);
- the bridge between primitive `%`-based `MlKem.ModQ` and the inductive
  `CongMod` model for arbitrary inputs and the already-checked table products;
- totality and correctness of higher-layer sampling, encoding, K-PKE, and
  KEM workers;
- full K-PKE/ML-KEM correctness, cryptographic security assumptions,
  malformed-input handling, and side-channel properties.

The BEAM runtime, Cure compiler/kernel, and foreign hash/XOF/randomness
implementations remain part of the implementation's trust boundary.
Consult [ASSESSMENT.md](ASSESSMENT.md) for the theorem-by-theorem inventory.

## References

- [FIPS 203](https://csrc.nist.gov/pubs/fips/203/final)
- [NIST ACVP-Server test vectors](https://github.com/usnistgov/ACVP-Server)
- [Cure issue #98](https://github.com/cure-lang/cure-lang/issues/98)
- [ML-KEM overview](https://en.wikipedia.org/wiki/ML-KEM)

## License

MIT, as declared by the project. This repository does not currently include
a standalone `LICENSE` file.
