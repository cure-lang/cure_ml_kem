#!/usr/bin/python3
"""Run Cure in a 4 GiB, zero-swap scope with an independent hard deadline."""

import os
from pathlib import Path
import signal
import subprocess
import sys
import time
import uuid


ROOT = Path(__file__).resolve().parent.parent
COMPILER = ROOT.parent / "cure-lang" / "cure"
DEADLINE = 120
MEMORY_GIB = 4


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
    group = scope_path()
    try:
        memory = int((group / "memory.max").read_text().strip())
        swap = int((group / "memory.swap.max").read_text().strip())
    except (OSError, TypeError, ValueError):
        print("Refusing to run without explicit cgroup memory/swap limits.", file=sys.stderr)
        return 2
    if memory > MEMORY_GIB * 1024**3 or swap != 0:
        print(f"Refusing to run outside a <={MEMORY_GIB} GiB, zero-swap cgroup.", file=sys.stderr)
        return 2
    testing = arguments == ["--self-test"]
    seconds = 1 if testing else DEADLINE
    if testing:
        command = [
            sys.executable, "-c",
            "import signal,time; signal.signal(signal.SIGTERM,signal.SIG_IGN); time.sleep(10)",
        ]
    else:
        command = ["/usr/bin/timeout", "--signal=KILL", f"{DEADLINE}s", str(COMPILER), *arguments]
    environment = os.environ.copy()
    environment["ERL_FLAGS"] = environment.get("ERL_FLAGS", "") + " +S 1:1"
    started = time.monotonic()
    process = subprocess.Popen(command, start_new_session=True, env=environment)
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
    print(
        f"bounded: elapsed={elapsed:.2f}s peak_scope_memory={peak} KiB "
        f"memory_limit={memory}B swap_limit={swap}B status={result}",
        flush=True,
    )
    return result if result >= 0 else 128 - result


def main(arguments):
    if arguments[:1] == ["--worker"]:
        return worker(arguments[1:])
    if not arguments:
        print("Usage: python3 scripts/cure_bounded.py <cure arguments> | --self-test", file=sys.stderr)
        return 2
    unit = f"cure-ml-kem-{uuid.uuid4().hex}.scope"
    command = [
        "systemd-run", "--user", "--scope", f"--unit={unit}",
        "-p", f"MemoryMax={MEMORY_GIB}G", "-p", "MemorySwapMax=0",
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
