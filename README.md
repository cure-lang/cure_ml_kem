# cure-ml-kem

An ML-KEM (FIPS 203) library written in [Cure](https://github.com/cure-lang/cure-lang).

ML-KEM is the Module-Lattice-Based Key-Encapsulation Mechanism standardised by
NIST in FIPS 203 (August 2024), derived from the CRYSTALS-Kyber submission. It
provides key generation, encapsulation, and decapsulation over the ring
`Z_q[x]/(x^256 + 1)` with `q = 3329`.

**Status: functional implementation with ACVP-vector coverage.** All three parameter sets (ML-KEM-512,
ML-KEM-768, ML-KEM-1024) reproduce the official NIST ACVP test vectors byte for
byte — ciphertexts, shared secrets, and decapsulation alike.
This is not a formal proof of ML-KEM correctness or cryptographic security.

## Modules

| Layer | Module | What it does |
|---|---|---|
| Byte/bit primitives | `MlKem.Bits` | byte packing, 16-bit words, 12-bit coefficient pairs |
| Modular arithmetic | `MlKem.ModQ` | `Z_3329` arithmetic, `Compress_d` / `Decompress_d` |
| Transforms | `MlKem.Ntt` | forward/inverse NTT, `MultiplyNTTs` |
| Stage model | `MlKem.NttStages` | recursive forward/inverse butterfly schedules |
| Stage proofs | `MlKem.NttProof` | kernel-checked schedule depths and root-index relation |
| Polynomials | `MlKem.Poly` | vectors, `ByteEncode_d` / `ByteDecode_d` |
| Sampling | `MlKem.Sample` | `H`, `G`, `J`, `PRF`, `XOF`, `SampleNTT`, `SamplePolyCBD` |
| PKE core | `MlKem.Kpke` | K-PKE keygen / encrypt / decrypt (Algorithms 13–15) |
| The KEM | `MlKem` | keygen / encapsulate / decapsulate (Algorithms 16–21) |
| Vectors | `MlKem.Vectors` | official NIST ACVP test data |
| Demo | `MlKem.Demo` | runnable tour |

## Usage

```cure
use MlKem

let p = params768()
let keys = keygen(p)              # (ek, dk)
let enc = encapsulate(keys.1, p)  # (shared_secret, ciphertext)
let k = decapsulate(keys.2, enc.2, p)
# k == enc.1
```

The `_from` variants take explicit seeds, which makes the whole scheme
deterministic and testable:

```cure
let keys = keygen_from(d, z, p)
let enc = encapsulate_from(keys.1, m, p)
```

### Parameter sets

| set | k | η₁ | η₂ | d_u | d_v | ek | dk | ct |
|---|---|---|---|---|---|---|---|---|
| ML-KEM-512 | 2 | 3 | 2 | 10 | 4 | 800 | 1632 | 768 |
| ML-KEM-768 | 3 | 2 | 2 | 10 | 4 | 1184 | 2400 | 1088 |
| ML-KEM-1024 | 4 | 2 | 2 | 11 | 5 | 1568 | 3168 | 1568 |

## Layout

    Cure.toml                 project manifest
    lib/bits.cure             byte and bit primitives
    lib/modq.cure             Z_3329 arithmetic and compression
    lib/ntt.cure              number-theoretic transform
    lib/ntt_stages.cure       recursive stage model used by the transform
    lib/ntt_proof.cure        checked stage-schedule theorems
    lib/poly.cure             polynomials, vectors, byte encoding
    lib/sample.cure           hashes, XOF, rejection and CBD sampling
    lib/kpke.cure             K-PKE (IND-CPA core)
    lib/mlkem.cure            ML-KEM (Fujisaki-Okamoto wrapper)
    lib/vectors.cure          NIST ACVP test vectors
    lib/demo.cure             runnable demo
    test/                     Std.Test suites

## Building and testing

```bash
cure check lib/mlkem.cure   # type-check one file
cure compile lib/           # compile the project to BEAM
cure test                   # run every test_* function under test/
cure run lib/demo.cure      # run the demo
```

## Design notes

**Nothing is hidden behind a crypto NIF.** Every operation is written in Cure
on top of `Std.Binary` and Erlang's bitwise BIFs. The only foreign calls are
the four hash primitives (`SHA3-256`, `SHA3-512`, `SHAKE128`, `SHAKE256`) and
the CSPRNG, all from `:crypto`.

**The NTT is verified against multiplication, not just itself.** A transform
that round-trips can still be the wrong transform. `test/ntt_test.cure` pins
the actual ring multiplication against a schoolbook implementation in
`Z_q[x]/(x^256 + 1)`, checks `x^255 · x = -1`, and checks the identity
element.

**The matrix index order is load-bearing.** FIPS 203 fixes
`A_hat[i][j] = SampleNTT(XOF(rho, j, i))` — the transposed order. Getting it
backwards still round-trips against itself, so only the official vectors catch
it. They do.

**Reduction is explicit.** Cure's `%` lowers to `erlang:rem/2`, which truncates
toward zero, so `-1 % 3329` is `-1` rather than `3328`. Every reduction goes
through `ModQ.mod_q/1`, which normalises the sign.

**The inverse NTT is un-normalised.** FIPS 203's `NTT^-1` runs seven butterfly
stages, so `inv_ntt(ntt(f))` is `f` scaled by 128. The library exposes
`inv_ntt_normalised` (which multiplies by `3303 = 128^-1 mod 3329`) and uses it
everywhere the true inverse is wanted.

**Decapsulation never fails loudly.** A ciphertext that does not re-encrypt to
itself yields `J(z || c)` instead of the real key. That is why `decapsulate`
returns a `Binary` rather than a `Result`, and why
`test/mlkem_test.cure` checks that a single flipped bit changes the output.

## Test coverage

152 tests, all passing:

- arithmetic, compression, and encoding round-trips
- the NTT against schoolbook multiplication
- hash primitives against published NIST vectors
- K-PKE round-trips for all three parameter sets
- ML-KEM round-trips, determinism, and implicit rejection
- **full FIPS 203 conformance against the official ACVP vectors**
- forward/inverse stage schedules and modular-arithmetic namespace precedence

## Formal proof scope

The six theorems in `MlKem.NttProof` establish both seven-stage schedule
depths, the forward/inverse root-index relationship, and stage-count defining
equations. The concrete schedules are reducible across module boundaries,
and both NTT drivers recurse on constructor-bound tails.

These are not proofs of butterfly correctness, transform round-trips, or
ML-KEM correctness. Integer-counter workers still need totality arguments,
and the modular arithmetic and list-bound invariants remain to be proved.
Package `.cureproof` export is also a separate unresolved toolchain issue.
See [ASSESSMENT.md](ASSESSMENT.md) for the audit and remaining obligations.

## References

- [FIPS 203: Module-Lattice-Based Key-Encapsulation Mechanism Standard](https://csrc.nist.gov/pubs/fips/203/final)
- [ML-KEM (Wikipedia)](https://en.wikipedia.org/wiki/ML-KEM)
- [NIST ACVP-Server test vectors](https://github.com/usnistgov/ACVP-Server)

## License

MIT.
