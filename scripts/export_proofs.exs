# Run only through cure_bounded.py --export-proofs. The worker applies the
# same cgroup, scheduler, timeout and independent watchdog as the Cure CLI.
# Standalone Elixir avoids invoking Mix's compile alias during collection.
{:ok, _applications} = Application.ensure_all_started(:cure)
root = Path.expand("..", __DIR__)

{collection_root, part, snapshot} =
  case System.argv() do
    [] ->
      {root, nil, nil}

    [view, group, source_digest] when group in ["core", "domain", "refinement", "schedule"] ->
      {view, group, source_digest}
  end

validate_inputs = fn ->
  if part do
    inputs = collection_root |> Path.join("inputs.json") |> File.read!() |> :json.decode()

    Enum.each(inputs, fn {path, expected} ->
      actual =
        collection_root
        |> Path.join(path)
        |> File.read!()
        |> then(&:crypto.hash(:sha256, &1))
        |> Base.encode16(case: :lower)

      if actual != expected, do: raise("Validation snapshot changed: #{path}")
    end)
  end
end

validate_inputs.()

collected =
  if part == "schedule" do
    # Canonical compilation and the other export phases cover the complete
    # closure. Check this root with exactly the public API used by collect/1;
    # its imports still undergo normal dependency/interface validation.
    owner = "MlKem.ScheduleReadProof"
    path = Path.join(collection_root, "proofs/schedule_read_proof.cure")

    source_roots = [
      Path.join(collection_root, "lib"),
      Path.join(collection_root, "proofs")
    ]

    source = File.read!(path)
    {:ok, ast} = Cure.Compiler.parse_source(source, file: path, source_roots: source_roots)

    proof_ast = fn recur, node ->
      case node do
        {:container, meta, _children} ->
          Keyword.get(meta, :container_type) == :proof and
            to_string(Keyword.get(meta, :name)) == owner

        {:block, _meta, children} ->
          Enum.any?(children, &recur.(recur, &1))

        _ ->
          false
      end
    end

    true = proof_ast.(proof_ast, ast)

    {:ok, %Cure.Elab.Env{} = env} =
      Cure.Compiler.check_source(source,
        file: path,
        source_roots: source_roots
      )

    definitions =
      env.defs
      |> Enum.filter(fn {name, _definition} -> Cure.Elab.Name.owner(name) == owner end)
      |> Enum.sort_by(&elem(&1, 0))

    Enum.each(definitions, fn {_name, definition} ->
      true = is_map(definition) and definition.body != nil
      false = match?({:extern, _}, definition.body)
      false = Cure.Elab.Erase.has_hole?(definition.body)
    end)

    theorems =
      Enum.map(definitions, fn {name, definition} -> %{name: name, type: definition.type} end)

    listed = MapSet.new(theorems, &to_string(&1.name))

    required =
      Regex.scan(~r/^  fn ([A-Za-z0-9_]+)/m, source, capture: :all_but_first)
      |> List.flatten()
      |> MapSet.new(&"#{owner}##{&1}")

    true = MapSet.size(required) > 0 and MapSet.subset?(required, listed)

    [
      %{
        module: owner,
        kind: :kernel_proof,
        statement: %{module: owner, theorems: theorems},
        witness: %{schema: 1, env: Cure.Elab.Env.to_core(env)}
      }
    ]
  else
    {:ok, [_ | _] = certificates} = Cure.Project.Proof.collect(collection_root)
    certificates
  end

validate_inputs.()

owners =
  case part do
    "domain" ->
      MapSet.new(["MlKem.LookupDomainProof", "MlKem.PointwiseRefinementProof"])

    "refinement" ->
      MapSet.new(["MlKem.NttRefinementProof"])

    "schedule" ->
      MapSet.new(["MlKem.ScheduleReadProof"])

    _ ->
      (Path.wildcard(Path.join(collection_root, "lib/**/*.cure")) ++
         Path.wildcard(Path.join(collection_root, "proofs/**/*.cure")))
      |> Enum.flat_map(fn path ->
        Regex.scan(~r/^proof\s+([A-Za-z0-9_.]+)/m, File.read!(path), capture: :all_but_first)
        |> List.flatten()
      end)
      |> MapSet.new()
  end

# Auxiliary closures also check proof owners exported by other partitions.
# Only duplicate certificate owners are omitted; their sources are checked.
certificates = Enum.filter(collected, &MapSet.member?(owners, &1.module))
true = MapSet.new(certificates, & &1.module) == owners
true = length(certificates) == MapSet.size(owners)
true = certificates != []
bytes = Cure.Project.Proof.serialize(certificates)
digest = :crypto.hash(:sha256, bytes) |> Base.encode16(case: :lower)

replay_root =
  if part,
    do: Path.join([root, "_build", "proofs", snapshot]),
    else: Path.join([root, "_build", "proofs", digest])

directory = if part, do: Path.join([replay_root, part, digest]), else: replay_root
destination = Path.join(directory, "cure_ml_kem.cureproof")
File.mkdir_p!(Path.dirname(destination))
File.write!(destination, bytes)
IO.puts("Collected #{length(certificates)} certificates: #{destination}")
IO.puts("Strict replay directory: #{replay_root}")
