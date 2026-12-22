import hashlib
import json

import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from smart_spatial_system.adaptive.release_gates import verify_release_candidate

_PRODUCERS = {
    "semantic": "scripts/evaluate_decision_provider.py",
    "calibration": "scripts/evaluate_decision_provider.py",
    "load": "scripts/benchmark_backend_runtime.py",
    "fault": "pytest fault campaign",
    "wheel": "pip wheel and isolated install",
    "legacy": "pytest compatibility suite",
    "security": "independent security review",
    "correctness": "independent correctness review",
    "handoff": "handoff manifest validator",
}


def fabricated_reports(tmp_path):
    values = {
        "semantic": {"status": "passed", "holdout_hash": "a" * 64,
                     "false_acceptances": 0},
        "calibration": {"status": "passed", "synthetic": False},
        "load": {"status": "passed", "contexts": 20, "runs_per_context": 5,
                 "completed_runs": 100},
        "fault": {"status": "passed", "scenarios": ["worker_kill", "db_outage",
                   "object_store_outage", "cancel_race", "provider_timeout", "replay"]},
        "wheel": {"status": "passed", "installed_outside_checkout": True},
        "legacy": {"status": "passed", "contract_matrix": "b" * 64},
        "security": {"status": "approved"},
        "correctness": {"status": "accept"},
        "handoff": {"status": "passed", "operator_guide": True,
                    "s3geo_guide": True, "rollback": True,
                    "host_matrix_release_targets_verified": True},
    }
    for name, report in values.items():
        report.update({"producer": _PRODUCERS[name], "run_id": "fabricated-" + name,
                       "git_revision": "f" * 40, "release_id": "release-1",
                       "command_exit_code": 0})
        path = tmp_path / f"{name}.json"
        payload = json.dumps(report, sort_keys=True).encode()
        path.write_bytes(payload)
        report["artifact_path"] = path.name
        report["artifact_sha256"] = hashlib.sha256(payload).hexdigest()
    return values


def _public_key_hex(key):
    return key.public_key().public_bytes(
        serialization.Encoding.Raw, serialization.PublicFormat.Raw
    ).hex()


def _sign_reports(tmp_path, values, key):
    for report in values.values():
        report.pop("artifact_path", None)
        report.pop("artifact_sha256", None)
        canonical = json.dumps(report, sort_keys=True, separators=(",", ":"),
                               ensure_ascii=False).encode()
        report["attestation_ed25519_signature"] = key.sign(canonical).hex()
        payload = json.dumps(report, sort_keys=True).encode()
        path = tmp_path / f'{report["run_id"]}.json'
        path.write_bytes(payload)
        report["artifact_path"] = path.name
        report["artifact_sha256"] = hashlib.sha256(payload).hexdigest()


def _manifest(tmp_path):
    value = {"schema_version": 1, "evidence_root": str(tmp_path),
             "release_id": "release-1", "git_revision": "f" * 40,
             "enabled_domains": [], "feature_flags": {"adaptive": False}}
    signed = {key: item for key, item in value.items() if key != "evidence_root"}
    value["manifest_hash"] = hashlib.sha256(json.dumps(
        signed, sort_keys=True, separators=(",", ":"), ensure_ascii=False,
        allow_nan=False
    ).encode()).hexdigest()
    return value


def _bind_manifest(tmp_path, values, manifest):
    for report in values.values():
        report.pop("artifact_path", None)
        report.pop("artifact_sha256", None)
        report["manifest_hash"] = manifest["manifest_hash"]
        payload = json.dumps(report, sort_keys=True).encode()
        path = tmp_path / f'{report["run_id"]}.json'
        path.write_bytes(payload)
        report["artifact_path"] = path.name
        report["artifact_sha256"] = hashlib.sha256(payload).hexdigest()


def test_self_authored_unsigned_status_artifacts_cannot_pass_release_gate(tmp_path, monkeypatch):
    key = Ed25519PrivateKey.generate()
    monkeypatch.setenv("M6_RELEASE_ATTESTATION_PUBLIC_KEY", _public_key_hex(key))
    manifest = _manifest(tmp_path)
    evidence = fabricated_reports(tmp_path)
    _bind_manifest(tmp_path, evidence, manifest)
    with pytest.raises(ValueError, match="attestation"):
        verify_release_candidate(manifest, evidence)


def test_release_rejects_missing_or_tampered_evidence_artifact(tmp_path, monkeypatch):
    key = Ed25519PrivateKey.generate()
    monkeypatch.setenv("M6_RELEASE_ATTESTATION_PUBLIC_KEY", _public_key_hex(key))
    manifest = _manifest(tmp_path)
    evidence = fabricated_reports(tmp_path)
    _bind_manifest(tmp_path, evidence, manifest)
    (tmp_path / evidence["calibration"]["artifact_path"]).write_text("{}")
    with pytest.raises(ValueError, match="hash mismatch"):
        verify_release_candidate(manifest, evidence)


def test_signed_evidence_from_another_revision_cannot_be_replayed(tmp_path, monkeypatch):
    key = Ed25519PrivateKey.generate()
    monkeypatch.setenv("M6_RELEASE_ATTESTATION_PUBLIC_KEY", _public_key_hex(key))
    manifest = _manifest(tmp_path)
    evidence = fabricated_reports(tmp_path)
    _bind_manifest(tmp_path, evidence, manifest)
    evidence["calibration"]["git_revision"] = "e" * 40
    _sign_reports(tmp_path, evidence, key)
    with pytest.raises(ValueError, match="target release"):
        verify_release_candidate(manifest, evidence)


def test_manifest_content_hash_is_verified_and_signed(tmp_path, monkeypatch):
    key = Ed25519PrivateKey.generate()
    monkeypatch.setenv("M6_RELEASE_ATTESTATION_PUBLIC_KEY", _public_key_hex(key))
    manifest = _manifest(tmp_path)
    evidence = fabricated_reports(tmp_path)
    _bind_manifest(tmp_path, evidence, manifest)
    _sign_reports(tmp_path, evidence, key)
    altered = {**manifest, "feature_flags": {"adaptive": True}}
    with pytest.raises(ValueError, match="manifest hash"):
        verify_release_candidate(altered, evidence)


def test_release_requires_verified_rollout_target_hosts(tmp_path, monkeypatch):
    key = Ed25519PrivateKey.generate()
    monkeypatch.setenv("M6_RELEASE_ATTESTATION_PUBLIC_KEY", _public_key_hex(key))
    manifest = _manifest(tmp_path)
    evidence = fabricated_reports(tmp_path)
    evidence["handoff"]["host_matrix_release_targets_verified"] = False
    _bind_manifest(tmp_path, evidence, manifest)
    _sign_reports(tmp_path, evidence, key)
    with pytest.raises(ValueError, match="release target host"):
        verify_release_candidate(manifest, evidence)


def test_oversized_artifact_is_rejected_before_reading(tmp_path, monkeypatch):
    key = Ed25519PrivateKey.generate()
    monkeypatch.setenv("M6_RELEASE_ATTESTATION_PUBLIC_KEY", _public_key_hex(key))
    manifest = _manifest(tmp_path)
    evidence = fabricated_reports(tmp_path)
    _bind_manifest(tmp_path, evidence, manifest)
    path = tmp_path / evidence["calibration"]["artifact_path"]
    path.write_bytes(b"x" * (5 * 1024 * 1024 + 1))
    with pytest.raises(ValueError, match="size limit"):
        verify_release_candidate(manifest, evidence)
