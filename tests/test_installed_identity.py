import tempfile
import unittest
import warnings
from pathlib import Path
from zipfile import ZipFile

from insurflow.installed_identity import verify_installed_files


class InstalledIdentityTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        base = Path(self.temp.name)
        self.root = base / "insurflow"
        self.root.mkdir()
        (self.root / "web").mkdir()
        self.files = {"__init__.py": b"version = 1\n", "web/style.css": b"body {}"}
        for name, data in self.files.items():
            (self.root / name).write_bytes(data)
        self.wheel = base / "candidate.whl"
        self.archive()

    def archive(self, extra=()):
        with ZipFile(self.wheel, "w") as z:
            for name, data in self.files.items():
                z.writestr("insurflow/" + name, data)
            z.writestr("insurflow-0.4.0rc3.dist-info/METADATA", "not part of package tree")
            for name, data in extra:
                z.writestr(name, data)

    def verify(self):
        return verify_installed_files(self.wheel, self.root)

    def test_exact_tree_and_cache(self):
        cache = self.root / "__pycache__"
        cache.mkdir()
        (cache / "__init__.cpython-310.pyc").write_bytes(b"cache ignored")
        result = self.verify()
        self.assertEqual(result["package_files"], 2)
        self.assertEqual(result["status"], "source_and_assets_match")
        self.assertRegex(result["wheel_sha256"], r"^[0-9a-f]{64}$")

    def test_same_size_source_or_asset_change(self):
        for name, original in self.files.items():
            with self.subTest(name=name):
                path = self.root / name
                path.write_bytes(b"X" + original[1:])
                with self.assertRaisesRegex(ValueError, "differs"):
                    self.verify()
                path.write_bytes(original)
        self.verify()

    def test_missing_extra_and_wrong_case(self):
        path = self.root / "web/style.css"
        path.unlink()
        with self.assertRaisesRegex(ValueError, "Missing"):
            self.verify()
        path.write_bytes(self.files["web/style.css"])
        for extra in ("extra.py", "other.js"):
            (self.root / extra).write_text("extra")
            with self.assertRaisesRegex(ValueError, "Unexpected"):
                self.verify()
            (self.root / extra).unlink()
        path.unlink()
        (self.root / "web/STYLE.css").write_bytes(self.files["web/style.css"])
        with self.assertRaises(ValueError):
            self.verify()

    def test_unexpected_directory_and_cache_contents(self):
        (self.root / "unknown").mkdir()
        with self.assertRaisesRegex(ValueError, "Unexpected installed directory"):
            self.verify()
        (self.root / "unknown").rmdir()
        cache = self.root / "__pycache__"
        cache.mkdir()
        (cache / "hidden.py").write_bytes(b"unexpected")
        with self.assertRaisesRegex(ValueError, "cache"):
            self.verify()

    def test_symlink_rejected(self):
        path = self.root / "extra.py"
        try:
            path.symlink_to(self.root / "__init__.py")
        except (OSError, NotImplementedError):
            self.skipTest("Symlinks unavailable")
        with self.assertRaisesRegex(ValueError, "Symlink"):
            self.verify()

    def test_unsafe_or_duplicate_wheel_members(self):
        for name in ("insurflow/../outside.py", "insurflow/web\\escape.js",
                     "insurflow/__init__.py", "insurflow/WEB/STYLE.CSS",
                     "insurflow/__pycache__/x.py", "insurflow/x.exe"):
            with self.subTest(name=name), warnings.catch_warnings():
                warnings.simplefilter("ignore", UserWarning)
                self.archive(((name, b"invalid"),))
                with self.assertRaisesRegex(ValueError, "Unsafe or duplicate"):
                    self.verify()

    def test_wheel_member_size_limit(self):
        self.archive((("insurflow/large.py", b"x" * 2_000_001),))
        with self.assertRaisesRegex(ValueError, "Unsafe or duplicate"):
            self.verify()


class ExpectedIdentityTests(unittest.TestCase):
    def test_expected_identity_is_paired_and_exact(self):
        from insurflow.evaluation_preflight import check_expected_identity
        digest = "b" * 64
        commit = "a" * 40
        manifest = {"version": "0.4.0rc3", "commit": commit,
                    "files": {"insurflow-0.4.0rc3-py3-none-any.whl": {"sha256": digest}}}
        self.assertFalse(check_expected_identity(manifest))
        self.assertTrue(check_expected_identity(manifest, commit, digest))
        for args in ((commit, None), (None, digest), ("a", digest), (commit, "b"),
                     ("c" * 40, digest), (commit, "d" * 64)):
            with self.subTest(args=args), self.assertRaises(ValueError):
                check_expected_identity(manifest, *args)

    def test_failed_identity_stops_before_replay(self):
        import json
        from unittest.mock import patch
        from insurflow.evaluation_preflight import preflight
        from insurflow.release_evaluation import COMPLETE_SCHEMA
        manifest = {"schema": COMPLETE_SCHEMA, "version": "0.4.0rc3", "commit": "a" * 40,
                    "files": {"insurflow-0.4.0rc3-py3-none-any.whl": {"sha256": "b" * 64}}}
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "evaluation-manifest.json").write_text(json.dumps(manifest))
            with patch("insurflow.evaluation_preflight.version", return_value="0.4.0rc3"), \
                    patch("insurflow.evaluation_preflight.verify"), \
                    patch("insurflow.evaluation_preflight.verify_installed_files") as identity, \
                    patch("insurflow.evaluation_preflight.verify_handoff") as handoff, \
                    patch("insurflow.evaluation_preflight.replay_case") as replay:
                with self.assertRaisesRegex(ValueError, "does not match"):
                    preflight(root, expected_commit="c" * 40, expected_wheel_sha256="b" * 64)
                identity.assert_not_called()
                handoff.assert_not_called()
                replay.assert_not_called()
                identity.side_effect = ValueError("Installed package differs")
                with self.assertRaisesRegex(ValueError, "Installed package differs"):
                    preflight(root, expected_commit="a" * 40, expected_wheel_sha256="b" * 64)
                handoff.assert_not_called()
                replay.assert_not_called()


if __name__ == "__main__":
    unittest.main()
