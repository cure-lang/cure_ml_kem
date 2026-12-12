defmodule CureMlKemTest do
  use ExUnit.Case, async: true

  for {variant, ek_size, dk_size, ct_size} <- [
        {:ml_kem_512, 800, 1632, 768},
        {:ml_kem_768, 1184, 2400, 1088},
        {:ml_kem_1024, 1568, 3168, 1568}
      ] do
    test "keygen / encapsulate / decapsulate roundtrip for #{variant}" do
      variant = unquote(variant)

      assert %{ek: unquote(ek_size), dk: unquote(dk_size), ct: unquote(ct_size)} ==
               CureMlKem.sizes(variant)

      {ek, dk} = CureMlKem.keygen(variant)
      assert byte_size(ek) == unquote(ek_size)
      assert byte_size(dk) == unquote(dk_size)

      {shared_secret, ct} = CureMlKem.encapsulate(ek, variant)
      assert byte_size(shared_secret) == 32
      assert byte_size(ct) == unquote(ct_size)

      assert CureMlKem.decapsulate(dk, ct, variant) == shared_secret
    end
  end

  test "deterministic keygen_from / encapsulate_from and implicit rejection" do
    d = :binary.copy(<<1>>, 32)
    z = :binary.copy(<<2>>, 32)
    m = :binary.copy(<<3>>, 32)

    {ek, dk} = CureMlKem.keygen_from(d, z, :ml_kem_768)
    {shared_secret, ct} = CureMlKem.encapsulate_from(ek, m, :ml_kem_768)
    assert CureMlKem.decapsulate(dk, ct, :ml_kem_768) == shared_secret

    <<first, rest::binary>> = ct
    tampered = <<Bitwise.bxor(first, 0xFF), rest::binary>>
    rejected = CureMlKem.decapsulate(dk, tampered, :ml_kem_768)
    assert byte_size(rejected) == 32
    refute rejected == shared_secret
  end
end
