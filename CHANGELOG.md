# Changelog

Notable changes to `cure_ml_kem` are recorded here. Versions follow
[Semantic Versioning](https://semver.org/).

## 0.2.0 — 2026-12-05

### Added

- `MlKem.NttStages`: an inductive `Level` schedule shared by the forward and
  inverse NTT drivers, with stage lengths, block counts, root indices,
  bounds predicates, and structural `Nat` helpers.
- `MlKem.NttProof`: 12 kernel-checked equality theorems for seven-stage
  schedule depths, stage-count equations, 256-coefficient schedule coverage,
  root-index bounds and slice relationships, and zero-polynomial lengths.
- `MlKem.ButterflyModel`: total inductive-integer butterfly definitions,
  supporting ring lemmas, and the witness-carrying `CongMod(q, x, y)` family.
  Universal proofs cover exact single-butterfly round-trips, modular
  congruence operations, conditional modular inversion, and conditional
  cancellation of a scale factor.
- `MlKem.ButterflyProof`: 11 kernel-checked equality theorems exposing the
  universal butterfly identities, seven doublings in the schedule model,
  and concrete modular-reduction, inverse-factor, and root-pair identities.
- Five arithmetic-namespace tests, 12 stage-model tests, and five
  butterfly-model tests, bringing the runtime suite from 135 to 157 tests.
- Build, proof-method, verification, and limitation documentation in
  `README.md` and `ASSESSMENT.md`.

### Changed

- Replaced integer-counter NTT stage recursion with explicit
  constructor-tail descent. Recursive NTT workers now use `Level` or
  decreasing `Nat` fuel and carry checked `@total(true)` declarations.
- Refactored `MlKem.ModQ.pow` onto a structurally decreasing, fuelled
  square-and-multiply worker. Positive exponents for nonzero residues are
  reduced modulo 3328; zero-base and nonpositive-exponent cases are handled
  explicitly.
- Marked arithmetic and schedule definitions needed by cross-module
  computation as `@reducible`.
- Enabled type checking explicitly in `Cure.toml`.
- Replaced the early reflexive `stages_self` proof with statements about
  actual schedule depths and arithmetic relationships.
- Clarified that the library's inverse NTT is unnormalised and requires
  multiplication by `3303 = 128^-1 mod 3329`.

### Toolchain integration

- Works with Cure's arithmetic-in-propositions support from
  [cure-lang/cure-lang#98](https://github.com/cure-lang/cure-lang/issues/98).
  Explicit `MlKem.ModQ` imports retain their modular semantics in the
  presence of ambient integer arithmetic.
- Supports the companion Cure compiler's kernel-replayable `.cureproof`
  collection and strict verification: two proof-container certificates
  include 23 authored equality theorems and 42 generated defining-equation
  lemmas. The congruence proofs and ring lemmas in
  `MlKem.ButterflyModel` are supporting checked definitions, not additional
  proof-container certificates.

### Verification scope

- The runtime suite retains the official ACVP-vector comparisons for all
  three parameter sets, NTT round-trips, and schoolbook negacyclic
  multiplication checks.
- The new proofs do not establish the complete 256-point NTT round-trip,
  polynomial multiplication correctness, K-PKE or ML-KEM correctness, or
  cryptographic security. The bridge between the inductive arithmetic model
  and primitive modular arithmetic on arbitrary inputs remains unproved.

## 0.1.0 — 2026-12-03

### Added

- Initial Cure implementation of ML-KEM-512, ML-KEM-768, and ML-KEM-1024
  over `Z_3329[x]/(x^256 + 1)`.
- Byte and bit operations, explicit modular reduction, compression and
  decompression, forward and inverse NTT, quadratic-pair NTT multiplication,
  and polynomial/vector encoding.
- SHA3-256, SHA3-512, SHAKE128, and SHAKE256 wrappers over Erlang/OTP
  `:crypto`, together with rejection and centred-binomial sampling.
- K-PKE key generation, encryption, and decryption; ML-KEM key generation,
  encapsulation, and decapsulation with implicit rejection.
- Randomised public entry points and deterministic `_from` variants for
  explicit seeds.
- Embedded official NIST ACVP vectors for all three parameter sets, a
  runnable demo, and 135 tests covering arithmetic, encoding, sampling,
  NTT/schoolbook agreement, K-PKE/ML-KEM round-trips, deterministic
  behaviour, implicit rejection, and reference-vector comparisons.
- `Cure.toml` project metadata and initial usage/build documentation.

The initial release supplied runtime test evidence, not a formal
correctness or security proof.
