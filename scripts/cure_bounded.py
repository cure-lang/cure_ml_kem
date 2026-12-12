#!/usr/bin/python3
"""Guard Cure at 4 GiB/120s; the explicit cold benchmark uses 16 GiB/300s."""

import hashlib
import json
import os
from pathlib import Path
import re
import signal
import subprocess
import sys
import time
import uuid


ROOT = Path(__file__).resolve().parent.parent
COMPILER = ROOT.parent / "cure-lang" / "cure"
DEADLINE = 120
MEMORY_GIB = 4
DOMAIN_FILES = {
    "proofs/lookup_domain_proof.cure",
    "proofs/lookup_domain.cure",
    "proofs/lookup_proof.cure",
    "proofs/lookup_model.cure",
    "lib/ntt_stages.cure",
    "lib/ntt.cure",
    "lib/ntt_indices.cure",
    "lib/modq.cure",
    "lib/bits.cure",
    "proofs/ntt_proof.cure",
    "proofs/ntt_access.cure",
    "proofs/ntt_access_proof.cure",
    "proofs/pointwise_refinement.cure",
    "proofs/pointwise_refinement_proof.cure",
}
DOMAIN_PROOF = "proofs/lookup_domain_proof.cure"
REFINEMENT_FILES = (
    DOMAIN_FILES
    - {
        "proofs/pointwise_refinement.cure", "proofs/pointwise_refinement_proof.cure",
        "proofs/ntt_proof.cure", "proofs/ntt_access.cure", "proofs/ntt_access_proof.cure",
    }
) | {"proofs/ntt_refinement.cure", "proofs/ntt_refinement_proof.cure"}
SCHEDULE_FILES = REFINEMENT_FILES | {
    "proofs/ntt_proof.cure", "proofs/ntt_access.cure", "proofs/ntt_access_proof.cure",
    "proofs/schedule_read.cure", "proofs/schedule_read_proof.cure",
}
PROOF_PARTITIONS = {
    "domain": DOMAIN_FILES,
    "refinement": REFINEMENT_FILES,
    "schedule": SCHEDULE_FILES,
}
PARTITIONED_PROOFS = {
    DOMAIN_PROOF: "MlKem.LookupDomainProof",
    "proofs/pointwise_refinement_proof.cure": "MlKem.PointwiseRefinementProof",
    "proofs/ntt_refinement_proof.cure": "MlKem.NttRefinementProof",
    "proofs/schedule_read_proof.cure": "MlKem.ScheduleReadProof",
}


def all_cure_sources():
    paths = []
    for folder in ("lib", "proofs"):
        root_dir = ROOT / folder
        if root_dir.exists():
            paths.extend(root_dir.rglob("*.cure"))
    return sorted(paths)


def source_files(part):
    files = sorted(path.relative_to(ROOT).as_posix() for path in all_cure_sources())
    if part == "core":
        return [path for path in files if path not in PARTITIONED_PROOFS]
    if part in PROOF_PARTITIONS:
        selected = PROOF_PARTITIONS[part]
        if not selected.issubset(files):
            raise RuntimeError(f"The {part} proof dependency closure is incomplete.")
        return [path for path in files if path in selected]
    raise ValueError("Expected core or a configured proof validation partition.")


def source_view(part, with_tests=False):
    for path, owner in PARTITIONED_PROOFS.items():
        if not (ROOT / path).read_text().startswith(f"proof {owner}\n"):
            raise RuntimeError("Only the checked proof-only containers may be partitioned.")
    files = all_cure_sources()
    if with_tests:
        files += sorted((ROOT / "test").rglob("*.cure"))
        if any("cure>" in (ROOT / path).read_text() for path in PARTITIONED_PROOFS):
            raise RuntimeError("Partitioned proof doctests need their own validation phase.")
    files.append(ROOT / "Cure.toml")
    bodies = {path.relative_to(ROOT).as_posix(): path.read_bytes() for path in files}
    hashes = {path: hashlib.sha256(body).hexdigest() for path, body in sorted(bodies.items())}
    digest = hashlib.sha256(json.dumps(hashes, sort_keys=True).encode()).hexdigest()
    view = ROOT / "_build" / "validation" / "sources" / digest / part
    selected = set(source_files(part))
    selected.update(
        path for path in bodies if not path.startswith(("lib/", "proofs/"))
    )
    unexpected = {
        path.relative_to(view).as_posix() for path in view.rglob("*.cure")
    } - selected
    if unexpected:
        raise RuntimeError(f"Unexpected source in immutable snapshot: {sorted(unexpected)}")
    receipt = {}
    for path in sorted(selected):
        target = view / path
        target.parent.mkdir(parents=True, exist_ok=True)
        if target.exists() and target.read_bytes() != bodies[path]:
            raise RuntimeError(f"Immutable validation snapshot was modified: {target}")
        target.write_bytes(bodies[path])
        receipt[path] = hashes[path]
    (view / "inputs.json").write_text(json.dumps(receipt, sort_keys=True) + "\n")
    return view, digest


def cold_test_view():
    view = ROOT / "_build" / "benchmarks" / f"cold-{uuid.uuid4().hex}"
    view.mkdir(parents=True, exist_ok=False)
    files = all_cure_sources()
    files += sorted((ROOT / "test").rglob("*.cure"))
    files.append(ROOT / "Cure.toml")
    receipt = {}
    for path in files:
        name = path.relative_to(ROOT)
        body = path.read_bytes()
        target = view / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(body)
        receipt[name.as_posix()] = hashlib.sha256(body).hexdigest()
    (view / "inputs.json").write_text(json.dumps(receipt, sort_keys=True) + "\n")
    if (view / "_build").exists():
        raise RuntimeError("Cold benchmark unexpectedly contains project build artifacts.")
    return view


def scope_path():
    for entry in Path("/proc/self/cgroup").read_text().splitlines():
        hierarchy, _controllers, group = entry.split(":", 2)
        if hierarchy == "0":
            return Path("/sys/fs/cgroup") / group.lstrip("/")
    return None


def scope_peak_kib():
    group = scope_path()
    return int((group / "memory.peak").read_text().strip()) // 1024


def kill_group(process):
    try:
        os.killpg(process.pid, signal.SIGKILL)
    except ProcessLookupError:
        pass
    process.wait()


def worker(arguments):
    benchmarking = arguments == ["--cold-test-benchmark"]
    memory_gib = 16 if benchmarking else MEMORY_GIB
    deadline = 300 if benchmarking else DEADLINE
    group = scope_path()
    try:
        memory = int((group / "memory.max").read_text().strip())
        swap = int((group / "memory.swap.max").read_text().strip())
    except (OSError, TypeError, ValueError):
        print("Refusing to run without explicit cgroup memory/swap limits.", file=sys.stderr)
        return 2
    if memory > memory_gib * 1024**3 or swap != 0:
        print(f"Refusing to run outside a <={memory_gib} GiB, zero-swap cgroup.", file=sys.stderr)
        return 2
    testing = arguments == ["--self-test"]
    seconds = 1 if testing else deadline
    working_directory = ROOT
    if testing:
        command = [
            sys.executable, "-c",
            "import signal,time; signal.signal(signal.SIGTERM,signal.SIG_IGN); time.sleep(10)",
        ]
    elif benchmarking:
        working_directory = cold_test_view()
        command = [
            "/usr/bin/timeout", "--signal=KILL", f"{deadline}s",
            str(COMPILER), "test", "--doctests",
        ]
    elif arguments[:1] in [["--export-proofs"], ["--test-core"]]:
        if arguments not in [
            ["--export-proofs"], ["--export-proofs", "core"],
            ["--export-proofs", "domain"], ["--export-proofs", "refinement"],
            ["--export-proofs", "schedule"],
            ["--test-core"],
        ]:
            print("Unsupported validation phase.", file=sys.stderr)
            return 2
        if arguments == ["--test-core"]:
            working_directory, _digest = source_view("core", with_tests=True)
            command = [
                "/usr/bin/timeout", "--signal=KILL", f"{DEADLINE}s",
                str(COMPILER), "test", "--doctests",
            ]
        else:
            command = export_command(arguments[1:])
    elif arguments[:1] == ["--compile-part"]:
        if len(arguments) != 2 or arguments[1] not in ["core", *PROOF_PARTITIONS]:
            print("Expected --compile-part core|domain|refinement|schedule.", file=sys.stderr)
            return 2
        part = arguments[1]
        command = [
            "/usr/bin/timeout", "--signal=KILL", f"{DEADLINE}s", str(COMPILER),
            "compile", *source_files(part), "--output-dir",
            str(ROOT / "_build" / "validation" / part / "ebin"),
        ]
    else:
        command = ["/usr/bin/timeout", "--signal=KILL", f"{DEADLINE}s", str(COMPILER), *arguments]
    environment = os.environ.copy()
    environment["ERL_FLAGS"] = environment.get("ERL_FLAGS", "") + " +S 1:1"
    started = time.monotonic()
    log = (working_directory / "test.log").open("w") if benchmarking else None
    # A chronological benchmark log retains both test and compiler diagnostics.
    process = subprocess.Popen(
        command, start_new_session=True, env=environment, cwd=working_directory,
        stdout=log, stderr=subprocess.STDOUT if benchmarking else None,
    )
    try:
        result = process.wait(timeout=seconds)
    except subprocess.TimeoutExpired:
        kill_group(process)
        result = 124
    except KeyboardInterrupt:
        kill_group(process)
        result = 130
    elapsed = time.monotonic() - started
    peak = scope_peak_kib()
    if benchmarking:
        log.close()
        matches = re.findall(
            r"^(\d+) passed, (\d+) failed$",
            (working_directory / "test.log").read_text(),
            re.MULTILINE,
        )
        summary = {
            "elapsed_seconds": round(elapsed, 2),
            "peak_scope_memory_kib": peak,
            "memory_limit_bytes": memory,
            "swap_limit_bytes": swap,
            "deadline_seconds": deadline,
            "schedulers": 1,
            "status": result,
            "passed": int(matches[-1][0]) if matches else None,
            "failed": int(matches[-1][1]) if matches else None,
            "proof_exclusions": [],
            "cold_project_build": True,
            "prebuilt_compiler_and_stdlib": True,
            "directory": str(working_directory),
        }
        (working_directory / "result.json").write_text(json.dumps(summary, indent=2) + "\n")
        print(json.dumps(summary, indent=2), flush=True)
    print(
        f"bounded: elapsed={elapsed:.2f}s peak_scope_memory={peak} KiB "
        f"memory_limit={memory}B swap_limit={swap}B status={result}",
        flush=True,
    )
    return result if result >= 0 else 128 - result


def export_command(arguments):
    paths = sorted((COMPILER.parent / "_build" / "dev" / "lib").glob("*/ebin"))
    if not paths:
        raise RuntimeError("Build the sibling compiler before exporting proofs.")
    command = ["/usr/bin/timeout", "--signal=KILL", f"{DEADLINE}s", "elixir"]
    for path in paths:
        command.extend(["-pa", str(path)])
    command.append(str(ROOT / "scripts" / "export_proofs.exs"))
    if arguments:
        view, digest = source_view(arguments[0])
        command.extend([str(view), arguments[0], digest])
    return command


def main(arguments):
    if arguments[:1] == ["--worker"]:
        return worker(arguments[1:])
    if not arguments:
        print(
            "Usage: cure_bounded.py <cure arguments> | --self-test | "
            "--export-proofs [core|domain|refinement|schedule] | "
            "--compile-part core|domain|refinement|schedule | --test-core | "
            "--cold-test-benchmark",
            file=sys.stderr,
        )
        return 2
    memory_gib = 16 if arguments == ["--cold-test-benchmark"] else MEMORY_GIB
    unit = f"cure-ml-kem-{uuid.uuid4().hex}.scope"
    command = [
        "systemd-run", "--user", "--scope", f"--unit={unit}",
        "-p", f"MemoryMax={memory_gib}G", "-p", "MemorySwapMax=0",
        f"--working-directory={ROOT}", "--",
        sys.executable, str(Path(__file__).resolve()), "--worker", *arguments,
    ]
    try:
        result = subprocess.run(command, check=False).returncode
        if result < 0:
            summary = subprocess.run(
                ["systemctl", "--user", "show", unit, "--property=Result", "--property=MemoryPeak"],
                capture_output=True, text=True, check=False,
            )
            print(summary.stdout, end="", flush=True)
        return result if result >= 0 else 128 - result
    except KeyboardInterrupt:
        subprocess.run(
            ["systemctl", "--user", "kill", "--kill-whom=all", "--signal=SIGKILL", unit],
            check=False,
        )
        return 130


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
