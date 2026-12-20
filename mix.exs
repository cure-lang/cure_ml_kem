defmodule CureMlKem.MixProject do
  use Mix.Project

  @app :cure_ml_kem
  @version "0.4.1"
  @source_url "https://github.com/cure-lang/cure_ml_kem"

  def project do
    [
      app: @app,
      version: @version,
      elixir: "~> 1.18",
      start_permanent: Mix.env() == :prod,
      compilers: [:cure] ++ Mix.compilers(),
      cure_paths: ["lib"],
      deps: deps(),
      description: description(),
      package: package(),
      docs: docs(),
      dialyzer: [
        exclude_files: ["/Cure\\..*\\.beam"]
      ],
      name: "CureMlKem",
      source_url: @source_url
    ]
  end

  def application do
    [
      extra_applications: [:logger, :crypto]
    ]
  end

  defp deps do
    [
      {:mix_cure, "~> 0.1"},
      {:ex_doc, "~> 0.34", only: :dev, runtime: false}
    ]
  end

  defp description do
    """
    NIST FIPS 203 ML-KEM (ML-KEM-512, ML-KEM-768, ML-KEM-1024) implemented in
    Cure with kernel-checked NTT proofs and an Elixir facade for BEAM projects.
    """
  end

  defp package do
    [
      name: @app,
      files: ~w(
        lib
        proofs
        Cure.toml
        mix.exs
        .formatter.exs
        README.md
        CHANGELOG.md
        LICENSE
      ),
      licenses: ["MIT"],
      maintainers: ["Aleksei Matiushkin"],
      links: %{
        "GitHub" => @source_url,
        "Documentation" => "https://hexdocs.pm/#{@app}",
        "Changelog" => "#{@source_url}/blob/main/CHANGELOG.md",
        "Cure" => "https://github.com/cure-lang/cure-lang"
      }
    ]
  end

  defp docs do
    [
      main: "readme",
      logo: "stuff/logo.png",
      extras: [
        "README.md",
        "CHANGELOG.md": [title: "Changelog"],
        "ASSESSMENT.md": [title: "Proof Assessment"],
        LICENSE: [title: "License"]
      ],
      source_url: @source_url,
      source_ref: "v#{@version}",
      canonical: "https://hexdocs.pm/#{@app}",
      filter_modules: fn mod, _meta ->
        not String.starts_with?(Atom.to_string(mod), "Cure.")
      end
    ]
  end
end
