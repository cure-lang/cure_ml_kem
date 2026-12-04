# ML-KEM proof status

This assessment covers the local Cure 0.38.0 work for
[Cure issue #98](https://github.com/cure-lang/cure-lang/issues/98).

## What is established

`lib/ntt_stages.cure` defines a recursive `Level` type. Both transform
drivers in `lib/ntt.cure` consume its constructor-bound tails, using the
same `len`, `forward_k`, and `inverse_k` tables described by the proofs.

`lib/ntt_proof.cure` contains six kernel-checked equality theorems:

- `forward_seven`: the actual forward schedule has seven stages.
- `backward_seven`: the actual backward schedule has seven stages.
- `inverse_index`: for every level, `inverse_k(l) = 2 * forward_k(l) - 1`.
  Its `Done` case concerns sentinel values, not a root-table access.
- `stages_done_empty`: the terminal level has zero stages.
- `stages_l2` and `stages_l128`: these constructors add one stage.

The concrete schedules are explicitly `@reducible`: a consumer needs their
bodies to compute across the module boundary. Without that annotation the
interface deliberately hides ordinary runtime definitions. This is not a
failure of recursive computation or a reason to weaken the kernel.

The former `stages_self` theorem has been replaced. It proved only
`stages(l) = stages(l)`; binding unused induction hypotheses did not prove
anything about schedule depth or transform correctness.

## Arithmetic is now expressible

Cure accepts arithmetic in proposition arguments, including signed
operands, `%`, and bitwise operators. Arithmetic terms remain distinct from
Boolean propositions and are not automatically wrapped in `IsTrue`.
Typed arithmetic lowering handles Float variables as well as integer
expressions.

The ambient `Std.Arithmetic.Int` API provides reducible `add`, `sub`, and
`mul`. An explicit `use MlKem.ModQ` takes precedence over those ambient
names. The namespace tests pin modular addition, subtraction, multiplication,
and the distinction between signed remainder and `mod_q`.

An ambient integer function named `rem` was an actual regression: it captured
the inferred remainder index in `Std.Data.Suffix` constructors. Restricting
the new ambient API to the three requested helpers fixes it without changing
Suffix or the kernel. Both direct elaboration and an isolated canonical
stdlib build with HEAD sources pass; the claimed pristine-baseline Suffix
failure was not reproduced.

## What is not proved

These theorems concern the stage model, not the butterfly calculations.
In particular, they do not establish:

- totality of the complete transform: butterfly, table-generation, and other
  workers still recurse on integer counters;
- coefficient-list lengths or bounds of every list/root-table access;
- the modular arithmetic laws needed by the butterflies;
- `inv_ntt_normalised(ntt(f)) = f` or polynomial multiplication correctness;
- K-PKE or ML-KEM correctness, or cryptographic security.

The unnormalised inverse scales by **128**, not 256. A seven-stage count
does not prove this arithmetic identity. The existing round-trip,
schoolbook-negacyclic multiplication, and official ACVP-vector tests remain
runtime evidence, not universal proofs.

The hash functions and CSPRNG are foreign trust roots. A cryptographic
security theorem would additionally need an explicit probabilistic model and
security assumptions; no impossibility claim about Cure's expressiveness is
made here.

## Package proof artifacts

`cure verify --strict` is separate from checking these source proofs. The
current compiler has no call site for `Cure.Project.Proof.deposit/1`, so
publication's collection path does not currently export these proofs as
`.cureproof` artifacts. The collector also suppresses per-file compile errors,
and `deposit/1` resets an existing collection table before inserting.

That package-proof subsystem needs a separate, kernel-replayable certificate
design and tests. Creating a token or receipt merely to make strict
verification pass would not export the proofs above. No such workaround is
used here.

## Validation

Use the rebuilt sibling compiler, rather than a stale installed executable:

    ../cure-lang/cure check lib/ntt_proof.cure
    ../cure-lang/cure compile lib
    ../cure-lang/cure test --doctests
    ../cure-lang/cure fmt --check

The proof tests also inspect both complete stage-length/root-index schedules.
The project manifest requests type checking explicitly; Cure's dependent
compiler checks source regardless of the legacy `type_check` setting.
