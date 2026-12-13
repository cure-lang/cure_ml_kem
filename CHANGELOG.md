# Changelog

Notable changes to `cure_ml_kem` are recorded here. Versions follow
[Semantic Versioning](https://semver.org/).

## 0.4.0 — 2026-12-13

### Added

- **Full Mix and Hex.pm package support via `mix_cure`**:
  - Added `mix.exs`, `mix.lock`, `.formatter.exs`, and standalone MIT `LICENSE`
    so `cure_ml_kem` can be consumed directly from Elixir/Mix projects and
    published to Hex.pm alongside the Cure registry.
  - Added the `CureMlKem` Elixir facade (`lib/cure_ml_kem.ex`) exposing
    `keygen/1`, `keygen_from/3`, `encapsulate/2`, `encapsulate_from/3`,
    `decapsulate/3`, `same_bytes?/2`, and parameter-set helpers for
    `:ml_kem_512`, `:ml_kem_768`, and `:ml_kem_1024`.
  - Added ExUnit facade tests (`test/cure_ml_kem_test.exs`, `test/test_helper.exs`)
    and Mix/Hex build and publish steps in `.github/workflows/ci.yml` and
    `.github/workflows/release.yml`.

### Changed

- **Dedicated `proofs/` source root**:
  - Declared `source_paths = ["lib"]` and `proof_paths = ["proofs"]` in
    `Cure.toml` and relocated all 20 proof and proof-model modules from `lib/`
    into `proofs/`, keeping runtime library modules cleanly separated from
    formal proof artifacts.
  - Updated `scripts/cure_bounded.py`, `scripts/export_proofs.exs`,
    `scripts/test_cure_bounded.py`, and CI workflows to discover and validate
    sources across both `lib/` and `proofs/`.
- **Formatting and linter cleanup**:
  - Normalized imports and whitespace across all 48 Cure source, proof, and
    test modules to satisfy `cure fmt --check`.

### Fixed

- Updated `scripts/export_proofs.exs` to pass `source_roots` (`lib/` and
  `proofs/`) to `Cure.Compiler.parse_source/2` and align the `schedule`
  partition with `%Cure.Elab.Env{}` and `Cure.Elab.Env.to_core/1`.

## 0.3.0 — 2026-12-07

### Added

- **NTT shape, stage-fuel, and terminal-stage proofs** (`MlKem.NttProof`,
  expanded from 12 to 41 kernel-checked theorems):
  - Universal list-length preservation for coefficient updates (`set_at_int`,
    `set_at_branch`), modular scaling (`scale`), every forward and inverse NTT
    worker (`ntt_butterflies`, `ntt_pass`, `ntt_stage`, `ntt_stages`, `ntt`,
    and inverse counterparts), both root-table generators (`zetas_from`,
    `zetas`, `inv_zetas_from`, `inv_zetas`), `pointwise_pairs`, `pointwise`,
    `poly_mul`, and equal-length `poly_add`/`poly_sub`.
  - Structural stage-fuel agreement with the integer stage tables
    (`blocks_fuel_matches_table`, `len_fuel_matches_table`), terminal-stage
    no-op identities (`ntt_done_stage_identity`, `inv_ntt_done_stage_identity`),
    and function-equality transport helpers (`transport_length`,
    `transport_product_length`).
- **Generated root-table verification** (`MlKem.NttRoots`, `MlKem.NttRootProof`
  — 3 theorems):
  - Structural root-slice predicates and a literal 128-entry snapshot proved
    equal to the executable `zetas()` generator (`generated_root_table`).
  - Proofs that all 127 stage root-pair products across all seven levels equal
    `3328` under primitive `MlKem.ModQ.mul` (`snapshot_stage_root_pairs`,
    `actual_stage_root_pairs`).
- **Shared index arithmetic and conditional access-trace invariants**
  (`MlKem.NttIndices`, `MlKem.NttAccess`, `MlKem.NttAccessProof` — 36 theorems):
  - Shared executable index/cursor helpers (`pointwise_lo`, `pointwise_hi`,
    `pointwise_next_i`, and NTT block/butterfly index helpers) reused by both
    `MlKem.Ntt` and proof predicates.
  - Value-aware conditional index-range/list-shape trace invariants for forward
    and inverse counters, butterflies, blocks, stages, full public schedules
    (`ntt_accesses_bounded`, `inv_ntt_accesses_bounded`), pointwise pairs
    (`pointwise_counters_bounded`, `pointwise_entry_accesses_bounded`), and the
    complete multiplication pipeline (`poly_mul_accesses_bounded`), with checked
    functional formulas and worker coupling equations.
- **Generic and fixed-domain lookup refinement** (`MlKem.LookupModel`,
  `MlKem.LookupProof` — 5 theorems; `MlKem.LookupDomain`,
  `MlKem.LookupDomainProof` — 23 theorems):
  - Polymorphic equivalence of `Std.List.nth` and default extraction over
    `Std.List.at` (`nth_is_at_default`, `nth_of_some`, `nth_of_none`,
    `nth_default_independent`).
  - Native `Std.List.at` lookup success (`Some`) over all 256 coefficient
    indices (`0..255`) for every length-256 list and all 128 root indices
    (`0..127`) for every length-128 list, plus default-independent full list
    reconstruction.
- **Actual worker fallback refinement and complete public-schedule read
  success** (`MlKem.PointwiseRefinement`, `MlKem.PointwiseRefinementProof` — 9
  theorems; `MlKem.NttRefinement`, `MlKem.NttRefinementProof` — 28 theorems;
  `MlKem.ScheduleRead`, `MlKem.ScheduleReadProof` — 32 theorems):
  - Actual `pointwise_pairs` fallback independence across four independently
    chosen defaults, unconditional zero-default reference faithfulness
    (`zero_defaults_match`), and transport through `poly_mul`
    (`poly_mul_pointwise_defaults_unobservable`).
  - Checked selector-membership elimination, conditional forward/inverse
    butterfly-step and recursive worker fallback refinement over actual updated
    coefficient lists, and combined root/coefficient default transport.
  - Complete public `ntt_reads_success` and `inv_ntt_reads_success` discharged
    from an entry length-256 premise alone against the actual generated
    `zetas()` table, plus checked pass/stage output equality under arbitrary
    defaults.
- **Concrete arithmetic transport and `ModQ` congruence bridges**
  (`MlKem.ArithmeticModel`, `MlKem.ArithmeticProof` — 18 theorems;
  `MlKem.ModQBridge` — 5 checked `CongMod` lemmas):
  - Structural nonnegative `Nat`/`Int` arithmetic transport, the explicit
    quotient-127 normalization certificate `3303 * 128 - 1 = 3329 * 127`, and
    concrete bridges linking `MlKem.ModQ.mul(3303, 128)` and
    `MlKem.ModQ.mod_q(-1)` to inductive `CongMod(3329, _, _)`, plus
    unconditional model-level normalization of `128 * x` by `3303`.
- **Resource-bounded validation tooling and expanded test suites**:
  - `scripts/cure_bounded.py` and `scripts/export_proofs.exs`: fail-closed
    4 GiB / 120-second / zero-swap / single-scheduler runner with an
    independent process-group watchdog, partitioned canonical compilation
    (`core`, `domain`, `refinement`, `schedule`), immutable source-snapshot
    proof collection and strict replay, `--test-core` runtime test runs, and a
    16 GiB / 300-second `--cold-test-benchmark` measurement mode.
  - `scripts/test_cure_bounded.py`: 9 file-only regression tests for validation
    partition and snapshot integrity.
  - 146 new Cure runtime tests (bringing the suite from 157 to 303 tests across
    19 suites) covering generated root tables, structural stage fuel,
    conditional NTT/pointwise/pipeline access traces, lookup refinement,
    fixed-domain lookups, pointwise and NTT worker fallback refinement,
    complete schedule read success, and concrete `ModQ` bridges.

### Changed

- Replaced opaque bitwise extern wrappers in `MlKem.Bits` with equivalent
  kernel-computable Cure integer bitwise operators (`band`, `bor`, `bxor`,
  `bsl`, `bsr`), retaining independent signed-bignum and negative-shift runtime
  reference tests.
- Switched forward and inverse NTT stage entry points in `MlKem.Ntt` to pass
  structural `len_nat(l)` and `blocks_nat(l)` fuel directly instead of calling
  the `of_int` FFI conversion; extracted shared executable index/cursor helpers
  and butterfly steps into `MlKem.NttIndices` while preserving read defaults,
  update order, and malformed-input behaviour.
- Marked additional arithmetic, bitwise, and schedule helpers `@reducible` for
  cross-module kernel computation, and formatted all Cure sources with
  `cure fmt`.
- Updated `README.md` and `ASSESSMENT.md` with the 206-theorem proof inventory,
  31-module layout, partitioned bounded-validation workflow, cold-test
  benchmark measurements, and remaining trust boundaries.

### Toolchain integration

- Verified against companion Cure `0.38.0` compiler checkpoint `b294de415`
  (including head-first proof solving and checked shallow defining equations).
- Proof inventory expanded from 23 authored equalities in 2 proof containers to
  **206 authored equalities across 10 replayable `.cureproof` containers**
  (41 in `MlKem.NttProof`, 11 in `MlKem.ButterflyProof`, 3 in
  `MlKem.NttRootProof`, 36 in `MlKem.NttAccessProof`, 5 in `MlKem.LookupProof`,
  18 in `MlKem.ArithmeticProof`, 23 in `MlKem.LookupDomainProof`, 9 in
  `MlKem.PointwiseRefinementProof`, 28 in `MlKem.NttRefinementProof`, and 32 in
  `MlKem.ScheduleReadProof`), alongside checked ring and `CongMod` lemmas in
  `MlKem.ButterflyModel`, `MlKem.ArithmeticModel`, and `MlKem.ModQBridge`.
- All 31 library sources compile canonically across the four bounded partitions
  (`core`, `domain`, `refinement`, `schedule`), and all 10 exported `.cureproof`
  certificates strictly replay in a fresh VM (`cure verify --strict`).

### Verification scope

- Runtime conformance coverage retains the official NIST ACVP vectors for
  ML-KEM-512, ML-KEM-768, and ML-KEM-1024, NTT round-trips, and schoolbook
  negacyclic multiplication checks, alongside the expanded proof-boundary and
  malformed-input regressions (303 runtime tests plus 9 Python
  validation-boundary tests).
- Remaining unproved obligations: full 256-point normalised NTT round-trip and
  equivalence of NTT multiplication to schoolbook multiplication; general
  reflection from arbitrary native numeric bounds to lookup/membership evidence
  beyond checked finite domains; whole-transform fallback-output equality;
  universal refinement between primitive `%`-based `MlKem.ModQ` and inductive
  `CongMod`; totality and correctness of higher-layer sampling, encoding,
  K-PKE, and KEM workers; and cryptographic security or side-channel
  guarantees.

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
- GitHub Actions CI (`.github/workflows/ci.yml`) and tag-driven Release
  (`.github/workflows/release.yml`) workflows.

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
