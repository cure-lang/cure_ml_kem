defmodule CureMlKem do
  @moduledoc """
  Elixir facade over the FIPS 203 ML-KEM implementation written in
  [Cure](https://github.com/cure-lang/cure-lang).

  Supports `ML-KEM-512`, `ML-KEM-768`, and `ML-KEM-1024` over
  `Z_3329[x]/(x^256 + 1)`.

  ## Runtime requirement

  Before calling any function in this module, ensure the Cure standard library
  BEAM modules have been loaded into the VM (typically once in your
  `Application.start/2` and `test/test_helper.exs`):

      MixCure.ensure_stdlib!()

  ## Example

      {ek, dk} = CureMlKem.keygen(:ml_kem_768)
      {shared_secret, ciphertext} = CureMlKem.encapsulate(ek, :ml_kem_768)
      ^shared_secret = CureMlKem.decapsulate(dk, ciphertext, :ml_kem_768)
  """

  @ml_kem :"Cure.MlKem"

  @typedoc "Supported NIST FIPS 203 ML-KEM parameter sets."
  @type variant :: :ml_kem_512 | :ml_kem_768 | :ml_kem_1024

  @typedoc "Opaque Cure `MlKem.Kpke.Params` record."
  @type params :: tuple()

  @doc """
  Returns the Cure `MlKem.Kpke.Params` record for the given ML-KEM `variant`.
  """
  @spec params(variant()) :: params()
  def params(:ml_kem_512), do: @ml_kem.params512()
  def params(:ml_kem_768), do: @ml_kem.params768()
  def params(:ml_kem_1024), do: @ml_kem.params1024()

  @doc """
  Returns the byte sizes of the encapsulation key (`:ek`), decapsulation key
  (`:dk`), and ciphertext (`:ct`) for `variant`.
  """
  @spec sizes(variant()) :: %{ek: pos_integer(), dk: pos_integer(), ct: pos_integer()}
  def sizes(variant \\ :ml_kem_768) do
    p = params(variant)

    %{
      ek: @ml_kem.ek_bytes(p),
      dk: @ml_kem.dk_bytes(p),
      ct: @ml_kem.ct_bytes(p)
    }
  end

  @doc """
  Generates a fresh `{encapsulation_key, decapsulation_key}` pair using OTP's
  CSPRNG (`ML-KEM.KeyGen`, FIPS 203 Algorithm 19).
  """
  @spec keygen(variant()) :: {binary(), binary()}
  def keygen(variant \\ :ml_kem_768) do
    @ml_kem.keygen(params(variant))
  end

  @doc """
  Deterministically derives `{encapsulation_key, decapsulation_key}` from two
  32-byte seeds `d` and `z` (`ML-KEM.KeyGen_internal`, FIPS 203 Algorithm 16).
  """
  @spec keygen_from(binary(), binary(), variant()) :: {binary(), binary()}
  def keygen_from(<<_::binary-size(32)>> = d, <<_::binary-size(32)>> = z, variant \\ :ml_kem_768) do
    @ml_kem.keygen_from(d, z, params(variant))
  end

  @doc """
  Encapsulates a fresh 32-byte shared secret under `ek`, returning
  `{shared_secret, ciphertext}` (`ML-KEM.Encaps`, FIPS 203 Algorithm 20).
  """
  @spec encapsulate(binary(), variant()) :: {binary(), binary()}
  def encapsulate(ek, variant \\ :ml_kem_768) when is_binary(ek) do
    @ml_kem.encapsulate(ek, params(variant))
  end

  @doc """
  Deterministically encapsulates from a 32-byte message `m`, returning
  `{shared_secret, ciphertext}` (`ML-KEM.Encaps_internal`, FIPS 203 Algorithm 17).
  """
  @spec encapsulate_from(binary(), binary(), variant()) :: {binary(), binary()}
  def encapsulate_from(ek, <<_::binary-size(32)>> = m, variant \\ :ml_kem_768)
      when is_binary(ek) do
    @ml_kem.encapsulate_from(ek, m, params(variant))
  end

  @doc """
  Decapsulates `ciphertext` with `dk`, returning a 32-byte shared secret
  (`ML-KEM.Decaps`, FIPS 203 Algorithm 21).

  On tampered ciphertexts, ML-KEM performs implicit rejection and returns a
  pseudorandom 32-byte key derived from the secret seed `z`.
  """
  @spec decapsulate(binary(), binary(), variant()) :: binary()
  def decapsulate(dk, ciphertext, variant \\ :ml_kem_768)
      when is_binary(dk) and is_binary(ciphertext) do
    @ml_kem.decapsulate(dk, ciphertext, params(variant))
  end

  @doc """
  Generates a keypair, encapsulates a shared secret, decapsulates it, and
  returns the agreed 32-byte shared secret.
  """
  @spec roundtrip_key(variant()) :: binary()
  def roundtrip_key(variant \\ :ml_kem_768) do
    @ml_kem.roundtrip_key(params(variant))
  end
end
