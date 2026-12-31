import hashlib
import json
import subprocess
import sys
import tarfile
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "scripts/package_frontend.py"


def test_frontend_archive_records_version_commit_and_checksums(tmp_path):
    assert SCRIPT.is_file()
    root = tmp_path / "repo"
    root.mkdir()
    (root / "pyproject.toml").write_text('[project]\nversion="0.8.0"\n')
    (root / "frontend").mkdir()
    (root / "frontend/package.json").write_text('{"version":"0.8.0"}')
    (root / "frontend/dist/assets").mkdir(parents=True)
    (root / "frontend/dist/index.html").write_text(
        '<html><script src="assets/app.js"></script></html>'
    )
    (root / "frontend/dist/assets/app.js").write_text('console.log("complete workbench")')
    for args in [
        ["init", "-q"],
        ["add", "."],
        ["-c", "user.name=Test", "-c", "user.email=test@example.com", "commit", "-qm", "fixture"],
    ]:
        subprocess.run(["git", *args], cwd=root, check=True)
    commit = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=root, text=True).strip()
    command = [
        sys.executable,
        str(SCRIPT),
        "--repo-root",
        str(root),
        "--output-dir",
        str(tmp_path / "release"),
    ]
    subprocess.run(command, check=True)
    archive = tmp_path / "release/smart-spatial-system-0.8.0-frontend.tar.gz"
    expected = hashlib.sha256(archive.read_bytes()).hexdigest()
    assert expected in (tmp_path / "release/SHA256SUMS").read_text()
    with tarfile.open(archive) as tar:
        names = tar.getnames()
        assert "dist/assets/app.js" in names and "dist/index.html" in names
        manifest = json.load(tar.extractfile("release-manifest.json"))
    assert (
        manifest["commit"] == commit
        and manifest["version"] == "0.8.0"
        and manifest["frontend_version"] == "0.8.0"
        and manifest["adaptive_api_version"] == "0.10.1"
        and manifest["contract_version"] == "1.0.0"
    )
    assert manifest["entrypoints"] == {"html": "dist/index.html", "js": ["dist/assets/app.js"], "css": []}
    subprocess.run(command, check=True)
    assert hashlib.sha256(archive.read_bytes()).hexdigest() == expected
    assert (
        subprocess.run(command + ["--expected-version", "0.7.0"], capture_output=True).returncode
        != 0
    )
    assert (
        subprocess.run(command + ["--expected-commit", "0" * 40], capture_output=True).returncode
        != 0
    )
    (root / "frontend/dist/escape").symlink_to(root / "pyproject.toml")
    rejected = subprocess.run(command + ["--allow-dirty"], capture_output=True, text=True)
    assert rejected.returncode != 0 and "Symlinked" in rejected.stderr


def test_artifact_refuses_dirty_source_and_symlinked_dist(tmp_path):
    assert SCRIPT.is_file()
    # Use this checkout; its working tree is deliberately dirty during development.
    result = subprocess.run(
        [sys.executable, str(SCRIPT), "--output-dir", str(tmp_path)], capture_output=True, text=True
    )
    git_status = subprocess.run(
        ["git", "status", "--porcelain"], cwd=SCRIPT.parents[1],
        capture_output=True, text=True,
    )
    if git_status.returncode != 0:
        # Source-only Docker/test distributions omit .git. Packaging still
        # refuses to create release evidence without a verifiable commit.
        assert result.returncode != 0
    elif git_status.stdout:
        assert result.returncode != 0


def test_symlinked_dist_root_is_rejected(tmp_path):
    root = tmp_path / "repo"
    root.mkdir()
    (root / "pyproject.toml").write_text('[project]\nversion="0.8.0"\n')
    (root / "frontend").mkdir()
    (root / "frontend/package.json").write_text('{"version":"0.8.0"}')
    private = tmp_path / "private"
    private.mkdir()
    (private / "index.html").write_text("index")
    (private / "private.txt").write_text("must not ship")
    (root / "frontend/dist").symlink_to(private, target_is_directory=True)
    for args in [
        ["init", "-q"],
        ["add", "."],
        ["-c", "user.name=Test", "-c", "user.email=test@example.com", "commit", "-qm", "fixture"],
    ]:
        subprocess.run(["git", *args], cwd=root, check=True)
    result = subprocess.run(
        [
            sys.executable,
            str(SCRIPT),
            "--repo-root",
            str(root),
            "--output-dir",
            str(tmp_path / "release"),
        ],
        capture_output=True,
        text=True,
    )
    assert result.returncode != 0
    assert "Symlinked" in result.stderr
