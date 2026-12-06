# cure-ml-kem

**Version 0.2.0.** An ML-KEM implementation written in
[Cure](https://github.com/cure-lang/cure-lang), with kernel-checked proofs
of selected NTT properties and a runtime conformance-test suite.

ML-KEM is the Module-Lattice-Based Key-Encapsulation Mechanism standardised
in NIST FIPS 203, derived from CRYSTALS-Kyber. This library implements
ML-KEM-512, ML-KEM-768, and ML-KEM-1024 over `Z_3329[x]/(x^256 + 1)`.
The bundled official ACVP vectors reproduce ciphertexts, shared secrets,
and decapsulation results for all three parameter sets.

**This is not a fully verified ML-KEM implementation or a cryptographic
security certification.** The proofs cover schedules, selected bounds,
termination, and butterfly algebra; they do not yet connect all of those
results into an end-to-end theorem for the executable KEM. No constant-time
or side-channel-resistance guarantee is made.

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

This repository is a **Cure project**, not a Mix project: its manifest is
`Cure.toml`, there is no `mix.exs`, and `[dependencies]` is empty. Mix
commands below run only in the compiler checkout.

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
# Compile all library modules, including models and proof containers, to BEAM.
python3 scripts/cure_bounded.py compile lib/

# Check the proof statements and their implementations without emitting BEAM.
python3 scripts/cure_bounded.py check lib/ntt_proof.cure
python3 scripts/cure_bounded.py check lib/butterfly_proof.cure
python3 scripts/cure_bounded.py check lib/ntt_root_proof.cure
python3 scripts/cure_bounded.py check lib/ntt_access_proof.cure

# Execute all test_* functions and available doctests.
python3 scripts/cure_bounded.py test --doctests

# Collect and replay the current project's proof-container certificates.
python3 scripts/cure_bounded.py verify --strict

# Check Cure source formatting without changing it.
python3 scripts/cure_bounded.py fmt --check

# Run the end-to-end demo.
python3 scripts/cure_bounded.py run lib/demo.cure
```

The normal project BEAM output is under `_build/cure/project/ebin/`.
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
use the standard library and Erlang bitwise operations; hash/XOF primitives
and random bytes are delegated to OTP `:crypto`.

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
| `lib/ntt_access_proof.cure` | `MlKem.NttAccessProof` | Conditional butterfly, block, stage, and NTT-schedule invariants |
| `lib/butterfly_model.cure` | `MlKem.ButterflyModel` | Inductive integer algebra and modular congruence proofs |
| `lib/butterfly_proof.cure` | `MlKem.ButterflyProof` | Exported butterfly and concrete arithmetic equalities |
| `lib/poly.cure` | `MlKem.Poly` | Polynomial/vector operations and byte encoding |
| `lib/sample.cure` | `MlKem.Sample` | Hash/XOF wrappers, rejection sampling, CBD sampling |
| `lib/kpke.cure` | `MlKem.Kpke` | K-PKE key generation, encryption, and decryption |
| `lib/mlkem.cure` | `MlKem` | KEM API and implicit rejection |
| `lib/vectors.cure` | `MlKem.Vectors` | Embedded NIST ACVP data |
| `lib/demo.cure` | `MlKem.Demo` | Runnable demonstration |
| `test/` | `Std.Test` suites | Runtime regression and reference-vector checks |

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

There are **82 authored equality theorems in four `proof` containers**:
41 in `MlKem.NttProof`, 11 in `MlKem.ButterflyProof`, 3 in
`MlKem.NttRootProof`, and 27 in `MlKem.NttAccessProof`.
Additional checked ring and `CongMod` lemmas live in the ordinary
`MlKem.ButterflyModel` module; they are not included in that count.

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

### Conditional NTT access invariants

`MlKem.NttAccessProof` checks the full forward/inverse counter recurrences,
shared with the runtime through explicit index/cursor helpers. Functional
formula and one-step equations connect the actual butterfly/block functions
to the access predicates. Length preservation carries the input shape through
actual worker and stage outputs.

The stage/schedule theorems require coefficient length **256** and root-table
length **128**. `ntt_accesses_bounded` and `inv_ntt_accesses_bounded` use the
actual schedules and generated root table, leaving only the coefficient-length
proof as an explicit premise.

These are conditional **index-range/list-shape trace invariants**. They do not
add dependent guards to public APIs, establish a compiler access-effect system,
or prove generic `Std.List.nth`/default refinement. Pointwise/full multiplication
access composition, malformed-input guarantees, and functional NTT correctness
remain separate obligations.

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
the library sources, collects four `:kernel_proof` certificates, and replays
their listed theorem definitions through the kernel. The current export
includes all 82 authored theorems and generated defining-equation lemmas.
Each certificate contains theorem statements and
an embedded Core environment. Replay checks theorem ownership, statement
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

## Runtime tests and remaining proof gaps

The suite currently contains **197 runtime tests**:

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
  stage and full-transform access traces.

The ACVP comparisons are regression evidence, not an exhaustive proof or
a claim of NIST validation.

The main remaining proof obligations are:

- the full 256-point normalised NTT round-trip and NTT multiplication's
  equivalence to schoolbook multiplication;
- pointwise/full multiplication access composition and generic native-index
  lookup/default refinement beyond the conditional NTT trace invariants;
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
