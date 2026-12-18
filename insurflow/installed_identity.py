"""Compare installed package source and assets with a verified candidate wheel.

This detects stale or changed installations, not an adversary controlling the
interpreter. Use a fresh environment and independently authenticate the wheel.
"""
import hashlib
from pathlib import Path
import re
from zipfile import ZipFile


def verify_installed_files(wheel, package_root):
    root = Path(package_root)
    if root.is_symlink() or not root.is_dir():
        raise ValueError("Unsafe installed package root")
    expected = {}
    with ZipFile(wheel) as archive:
        for member in archive.infolist():
            name = member.filename
            if not name.startswith("insurflow/"):
                continue
            relative = name[len("insurflow/"):]
            parts = relative.split("/")
            if (not all(re.fullmatch(r"[A-Za-z0-9_.-]+", p) and p not in (".", "..", "__pycache__") for p in parts)
                    or not relative.endswith((".py", ".html", ".css", ".js"))
                    or member.is_dir() or (member.external_attr >> 16) & 0o170000 not in (0, 0o100000)
                    or member.file_size > 2_000_000 or relative.casefold() in expected):
                raise ValueError("Unsafe or duplicate candidate package member: " + name)
            expected[relative.casefold()] = (relative, member)
        if "__init__.py" not in expected or len(expected) > 1000 or sum(m.file_size for _, m in expected.values()) > 20_000_000:
            raise ValueError("Invalid candidate package inventory")
        expected_names = {name for name, _ in expected.values()}
        directories = {str(parent).replace("\\", "/") for name in expected_names for parent in Path(name).parents}
        actual = set()
        pending = [root]
        while pending:
            folder = pending.pop()
            for entry in folder.iterdir():
                relative = entry.relative_to(root).as_posix()
                if entry.is_symlink():
                    raise ValueError("Symlink in installed package: " + relative)
                if entry.is_dir():
                    if entry.name == "__pycache__":
                        if any(p.is_symlink() or not p.is_file() or p.suffix != ".pyc" for p in entry.iterdir()):
                            raise ValueError("Unexpected bytecode cache contents")
                    elif relative in directories:
                        pending.append(entry)
                    else:
                        raise ValueError("Unexpected installed directory: " + relative)
                elif entry.is_file() and relative in expected_names:
                    actual.add(relative)
                else:
                    raise ValueError("Unexpected installed file: " + relative)
        if actual != expected_names:
            raise ValueError("Missing installed package files: " + ", ".join(sorted(expected_names - actual)))
        for relative, member in expected.values():
            path = root / relative
            if path.stat().st_size != member.file_size or path.read_bytes() != archive.read(member):
                raise ValueError("Installed package differs from candidate: " + relative)
    return {"package_files": len(actual), "wheel_sha256": hashlib.sha256(Path(wheel).read_bytes()).hexdigest(),
            "status": "source_and_assets_match"}


def main():
    # This file can also be copied from a trusted checkout and executed outside
    # it using the candidate interpreter, before importing the candidate.
    import argparse
    import importlib.util
    import json

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("wheel", type=Path)
    args = parser.parse_args()
    spec = importlib.util.find_spec("insurflow")
    if spec is None or not spec.origin or not spec.submodule_search_locations:
        raise ValueError("Installed InsurFlow package not found")
    print(json.dumps(verify_installed_files(args.wheel, Path(spec.origin).parent), indent=2))


if __name__ == "__main__":
    main()
