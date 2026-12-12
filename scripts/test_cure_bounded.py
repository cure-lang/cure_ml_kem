"""File-only tests for the bounded runner's source-partition boundary."""

import importlib.util
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch


SPEC = importlib.util.spec_from_file_location(
    "bounded_under_test", Path(__file__).with_name("cure_bounded.py")
)
BOUNDED = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(BOUNDED)


class SourcePartitionTest(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.patch = patch.object(BOUNDED, "ROOT", self.root)
        self.patch.start()
        self.addCleanup(self.patch.stop)
        for name in set.union(*BOUNDED.PROOF_PARTITIONS.values()) | {"lib/extra.cure"}:
            path = self.root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text("mod Fixture\n")
        for path, owner in BOUNDED.PARTITIONED_PROOFS.items():
            (self.root / path).write_text(f"proof {owner}\n")
        (self.root / "Cure.toml").write_text('[project]\nname = "fixture"\n')
        (self.root / "test").mkdir()
        (self.root / "test" / "first.cure").write_text("mod FirstTest\n")
        (self.root / "test" / "second.cure").write_text("mod SecondTest\n")

    def test_partitions_cover_every_source(self):
        core = set(BOUNDED.source_files("core"))
        domain = set(BOUNDED.source_files("domain"))
        refinement = set(BOUNDED.source_files("refinement"))
        schedule = set(BOUNDED.source_files("schedule"))
        actual = {
            path.relative_to(self.root).as_posix()
            for folder in ("lib", "proofs")
            for path in (self.root / folder).rglob("*.cure")
        }
        self.assertEqual(core | domain | refinement | schedule, actual)
        for path in BOUNDED.PARTITIONED_PROOFS:
            self.assertNotIn(path, core)
            self.assertIn(path, domain | refinement | schedule)
        self.assertIn("lib/extra.cure", core)

    def test_cold_benchmark_includes_all_proofs_without_build_cache(self):
        view = BOUNDED.cold_test_view()
        for path in set.union(*BOUNDED.PROOF_PARTITIONS.values()) | {"test/first.cure", "test/second.cure"}:
            self.assertEqual((view / path).read_bytes(), (self.root / path).read_bytes())
        self.assertFalse((view / "_build").exists())
        self.assertNotEqual(view, BOUNDED.cold_test_view())

    def test_parts_share_snapshot_identity_and_copy_exact_source(self):
        core, core_digest = BOUNDED.source_view("core")
        domain, domain_digest = BOUNDED.source_view("domain")
        refinement, refinement_digest = BOUNDED.source_view("refinement")
        schedule, schedule_digest = BOUNDED.source_view("schedule")
        self.assertEqual(core_digest, domain_digest)
        self.assertEqual(core_digest, refinement_digest)
        self.assertEqual(core_digest, schedule_digest)
        for view in [core, domain, refinement, schedule]:
            receipt = json.loads((view / "inputs.json").read_text())
            for path in receipt:
                self.assertEqual((view / path).read_bytes(), (self.root / path).read_bytes())

    def test_modified_snapshot_is_rejected(self):
        view, _ = BOUNDED.source_view("core")
        (view / "lib" / "extra.cure").write_text("mod Changed\n")
        with self.assertRaisesRegex(RuntimeError, "snapshot was modified"):
            BOUNDED.source_view("core")

    def test_injected_snapshot_source_is_rejected(self):
        view, _ = BOUNDED.source_view("core")
        (view / "lib" / "injected.cure").write_text("mod Injected\n")
        with self.assertRaisesRegex(RuntimeError, "Unexpected source"):
            BOUNDED.source_view("core")

    def test_runtime_view_contains_every_test_and_runtime_source(self):
        view, _ = BOUNDED.source_view("core", with_tests=True)
        for path in ["test/first.cure", "test/second.cure", "lib/extra.cure"]:
            self.assertEqual((view / path).read_bytes(), (self.root / path).read_bytes())
        for path in BOUNDED.PARTITIONED_PROOFS:
            self.assertFalse((view / path).exists())

    def test_missing_domain_dependency_is_rejected(self):
        for part, path in [
            ("domain", self.root / "proofs/lookup_model.cure"),
            ("refinement", self.root / "proofs/ntt_refinement.cure"),
            ("schedule", self.root / "proofs/schedule_read.cure"),
        ]:
            with self.subTest(part=part):
                body = path.read_bytes()
                path.unlink()
                with self.assertRaisesRegex(RuntimeError, "dependency closure"):
                    BOUNDED.source_files(part)
                path.write_bytes(body)

    def test_runtime_container_cannot_be_excluded_as_a_proof(self):
        for path, owner in BOUNDED.PARTITIONED_PROOFS.items():
            with self.subTest(owner=owner):
                (self.root / path).write_text(f"mod {owner}\n")
                with self.assertRaisesRegex(RuntimeError, "proof-only"):
                    BOUNDED.source_view("core", with_tests=True)
                (self.root / path).write_text(f"proof {owner}\n")

    def test_omitted_doctests_are_rejected(self):
        for path, owner in BOUNDED.PARTITIONED_PROOFS.items():
            with self.subTest(owner=owner):
                (self.root / path).write_text(
                    f"proof {owner}\n  ## cure> must_not_be_skipped()\n"
                )
                with self.assertRaisesRegex(RuntimeError, "doctests"):
                    BOUNDED.source_view("core", with_tests=True)
                (self.root / path).write_text(f"proof {owner}\n")


if __name__ == "__main__":
    unittest.main()
