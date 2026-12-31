#!/usr/bin/env python3
"""Package the complete built workbench separately from the Python wheel."""

from __future__ import annotations

import argparse
import gzip
import hashlib
import io
import json
import subprocess
import tarfile
import tomllib
from html.parser import HTMLParser
from pathlib import Path


class _Entrypoints(HTMLParser):
    def __init__(self):
        super().__init__()
        self.js = []
        self.css = []

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "script" and attrs.get("src"):
            self.js.append(attrs["src"])
        if tag == "link" and attrs.get("rel") == "stylesheet" and attrs.get("href"):
            self.css.append(attrs["href"])


def _entry_path(value, contents):
    if not value or value.startswith(("//", "http:", "https:")) or "?" in value or "#" in value:
        raise ValueError("Invalid frontend entrypoint.")
    parts = Path(value.lstrip("/")).parts
    if not parts or any(part in (".", "..") for part in parts):
        raise ValueError("Invalid frontend entrypoint.")
    name = "dist/" + "/".join(parts)
    if name not in contents:
        raise ValueError("Frontend entrypoint is missing from dist.")
    return name


def package(
    root: Path, destination: Path, *, allow_dirty=False, expected_version=None, expected_commit=None
):
    root = root.resolve()
    version = tomllib.loads((root / "pyproject.toml").read_text())["project"]["version"]
    commit = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=root, text=True).strip()
    dirty = bool(
        subprocess.check_output(
            ["git", "status", "--porcelain", "--untracked-files=normal"], cwd=root
        )
    )
    if dirty and not allow_dirty:
        raise ValueError("Refusing to release a dirty source tree.")
    if expected_version and expected_version != version:
        raise ValueError("Release version does not match pyproject.toml.")
    if expected_commit and expected_commit != commit:
        raise ValueError("Release commit does not match HEAD.")
    dist = root / "frontend/dist"
    if dist.is_symlink() or dist.resolve() != dist.absolute():
        raise ValueError("Symlinked frontend dist roots are not permitted.")
    if not (dist / "index.html").is_file():
        raise ValueError("Build the complete frontend first.")
    contents = {}
    for path in sorted(dist.rglob("*")):
        if path.is_symlink():
            raise ValueError("Symlinked frontend assets are not permitted.")
        if path.is_file():
            contents["dist/" + str(path.relative_to(dist))] = path.read_bytes()
    entries = _Entrypoints()
    entries.feed(contents["dist/index.html"].decode("utf-8"))
    frontend_package = json.loads((root / "frontend/package.json").read_text())
    entrypoints = {
        "html": "dist/index.html",
        "js": [_entry_path(value, contents) for value in entries.js],
        "css": [_entry_path(value, contents) for value in entries.css],
    }
    if not entrypoints["js"]:
        raise ValueError("Frontend JavaScript entrypoint is missing.")
    manifest = {
        "version": version,
        "pypi_version": version,
        "frontend_version": frontend_package.get("version", version),
        "adaptive_api_version": "0.10.1",
        "commit": commit,
        "contract_version": "1.0.0",
        "dirty": dirty,
        "entrypoints": entrypoints,
        "files": {name: hashlib.sha256(data).hexdigest() for name, data in contents.items()},
    }
    contents["release-manifest.json"] = (
        json.dumps(manifest, sort_keys=True, indent=2) + "\n"
    ).encode()
    destination.mkdir(parents=True, exist_ok=True)
    name = f"smart-spatial-system-{version}-frontend.tar.gz"
    archive = destination / name
    with (
        archive.open("wb") as stream,
        gzip.GzipFile(fileobj=stream, mode="wb", mtime=0, filename="") as compressed,
    ):
        with tarfile.open(fileobj=compressed, mode="w") as tar:
            for path, data in sorted(contents.items()):
                info = tarfile.TarInfo(path)
                info.size = len(data)
                info.mode = 0o644
                tar.addfile(info, io.BytesIO(data))
    digest = hashlib.sha256(archive.read_bytes()).hexdigest()
    (destination / "SHA256SUMS").write_text(f"{digest}  {name}\n")
    (destination / "release-manifest.json").write_text(
        json.dumps(manifest, sort_keys=True, indent=2) + "\n"
    )
    return archive


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo-root", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--output-dir", type=Path, default=Path("artifacts/frontend-release"))
    parser.add_argument(
        "--allow-dirty", action="store_true", help="Candidate only; manifest records dirty=true."
    )
    parser.add_argument("--expected-version")
    parser.add_argument("--expected-commit")
    args = parser.parse_args()
    try:
        print(
            package(
                args.repo_root,
                args.output_dir,
                allow_dirty=args.allow_dirty,
                expected_version=args.expected_version,
                expected_commit=args.expected_commit,
            )
        )
    except ValueError as exc:
        parser.exit(1, f"{exc}\n")


if __name__ == "__main__":
    main()
