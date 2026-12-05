# ML-KEM proof status

This assessment covers the local Cure 0.38.0 work for
[Cure issue #98](https://github.com/cure-lang/cure-lang/issues/98).

## What is established

### 1. Stage schedule, bounds, and totality (`MlKem.NttStages`, `MlKem.Ntt`, `MlKem.NttProof`, `MlKem.ModQ`)

`lib/ntt_stages.cure` defines a recursive `Level` type and its per-level
`len`, `blocks`, `forward_k`, and `inverse_k` tables. Both transform drivers
in `lib/ntt.cure` consume `Level` constructor-bound tails, and every recursive
worker in `lib/ntt.cure` (`zetas_from`, `inv_zetas_from`, `ntt_stage`,
`ntt_stages`, `ntt_pass`, `ntt_butterflies`, `inv_ntt_stage`,
`inv_ntt_stages`, `inv_ntt_pass`, `inv_ntt_butterflies`, `pointwise_pairs`,
`zeros_nat`) as well as `MlKem.ModQ.pow` / `pow_bits` is structurally recursive
on `Level` or `Nat` and certified `@total(true)` by Cure's totality checker.

`lib/ntt_proof.cure` contains 12 kernel-checked `Equivalent` theorems:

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

### 3. Kernel-replayable `.cureproof` export and verification

In `../cure-lang`, `Cure.Project.Proof` and `Cure.Project.Proof.Verifier` now
export and replay `:kernel_proof` certificates:

- `Cure.Project.Proof.collect/1` checks every `lib/**/*.cure` file without
  suppressing compile errors, fixes `deposit/1` so multiple certificates are
  accumulated rather than clobbered, and exports a `:kernel_proof` certificate
  for every `proof` container (`MlKem.ButterflyProof`, `MlKem.NttProof`).
- `Cure.Project.Proof.Verifier.verify_one/2` replays every theorem in a
  `:kernel_proof` certificate directly through `Cure.Core.Kernel.check_def_type/2`
  and `Cure.Core.Kernel.check_def/2`, verifying owner matching, statement
  equality, absence of holes/externs, and totality certification.
- `../cure-lang/cure verify --strict` collects and replays both certificates
  (23 authored theorems plus 42 generated defining-equation lemmas) and fails
  closed on tampered bodies, statements, holes, missing definitions, or
  non-total proofs.

## What is not proved

These theorems establish stage schedules, bounds, totality of `MlKem.Ntt` and
`MlKem.ModQ.pow`, universal single-butterfly inverse algebra modulo `q`, and
7-stage `128`-scaling/normalisation. They do **not** yet establish:

- end-to-end 256-point `inv_ntt_normalised(ntt(f)) = f` or `poly_mul`
  equivalence to schoolbook multiplication in `Z_q[x]/(x^256 + 1)`;
- coefficient-list length preservation through `set_at`, `ntt_butterflies`,
  `ntt_pass`, `ntt`, and `inv_ntt` for arbitrary 256-element lists;
- equivalence between primitive `%`-based `MlKem.ModQ` and `CongMod(3329, _, _)`
  for arbitrary open integer inputs;
- totality of higher-layer integer-counter workers outside `MlKem.Ntt` and
  `MlKem.ModQ` (e.g. `lib/bits.cure`, `lib/poly.cure`, `lib/sample.cure`,
  `lib/kpke.cure`, `lib/mlkem.cure`);
- K-PKE or ML-KEM correctness, or cryptographic security.

The existing round-trip, schoolbook-negacyclic multiplication, and official
ACVP-vector tests remain runtime evidence for the full scheme. The hash
functions and CSPRNG are foreign trust roots.

## Validation

Use the rebuilt sibling compiler, rather than a stale installed executable:

    ../cure-lang/cure check lib/ntt_proof.cure
    ../cure-lang/cure check lib/butterfly_proof.cure
    ../cure-lang/cure compile lib
    ../cure-lang/cure test --doctests
    ../cure-lang/cure verify --strict
    ../cure-lang/cure fmt --check
