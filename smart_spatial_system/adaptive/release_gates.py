"""Evidence-based M6 release readiness checks."""

from __future__ import annotations

import hashlib
import json
import os
import re
import stat
from pathlib import Path
from typing import Any, Mapping

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

_FAULTS = {"worker_kill", "db_outage", "object_store_outage", "cancel_race",
           "provider_timeout", "replay"}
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


def verify_release_candidate(manifest: Mapping[str, Any],
                             reports: Mapping[str, Mapping[str, Any]]) -> dict:
    if not isinstance(manifest, Mapping) or manifest.get("schema_version") != 1:
        raise ValueError("unsupported release manifest")
    evidence_root = manifest.get("evidence_root")
    if not isinstance(evidence_root, str) or not evidence_root:
        raise ValueError("release evidence root is required")
    root = Path(evidence_root).resolve()
    release_id = manifest.get("release_id")
    expected_revision = manifest.get("git_revision")
    manifest_hash = manifest.get("manifest_hash")
    if (not isinstance(release_id, str) or not release_id.strip()
            or not isinstance(expected_revision, str)
            or not re.fullmatch(r"[0-9a-f]{40,64}", expected_revision)
            or not _hash(manifest_hash)):
        raise ValueError("release ID and target git revision are required")
    signed_manifest = {key: value for key, value in manifest.items()
                       if key not in {"manifest_hash", "evidence_root"}}
    computed_manifest_hash = hashlib.sha256(json.dumps(
        signed_manifest, sort_keys=True, separators=(",", ":"), ensure_ascii=False,
        allow_nan=False
    ).encode()).hexdigest()
    if manifest_hash != computed_manifest_hash:
        raise ValueError("release manifest hash does not match canonical contents")
    required = {"semantic", "calibration", "load", "fault", "wheel", "legacy",
                "security", "correctness", "handoff"}
    if not isinstance(reports, Mapping) or not required <= set(reports):
        raise ValueError("release evidence set is incomplete")
    public_key_hex = os.environ.get("M6_RELEASE_ATTESTATION_PUBLIC_KEY", "")
    if not re.fullmatch(r"[0-9a-fA-F]{64}", public_key_hex):
        raise ValueError("trusted Ed25519 release attestation public key is not configured")
    for name in sorted(required):
        if not isinstance(reports[name], Mapping):
            raise ValueError(f"{name} evidence must be a mapping")
        _verify_report_artifact(root, name, reports[name], bytes.fromhex(public_key_hex))
        report = reports[name]
        if (report.get("producer") != _PRODUCERS[name]
                or not isinstance(report.get("run_id"), str) or not report["run_id"].strip()
                or not isinstance(report.get("git_revision"), str)
                or not report["git_revision"].strip()
                or report.get("command_exit_code") != 0):
            raise ValueError(f"{name} evidence lacks independent run provenance")
        if (report.get("release_id") != release_id
                or report.get("git_revision") != expected_revision
                or report.get("manifest_hash") != computed_manifest_hash):
            raise ValueError(f"{name} evidence does not match target release")
    semantic = reports["semantic"]
    if (semantic.get("status") != "passed" or semantic.get("false_acceptances") != 0
            or not _hash(semantic.get("holdout_hash"))):
        raise ValueError("semantic holdout evidence is missing or unsafe")
    calibration = reports["calibration"]
    if calibration.get("status") != "passed" or calibration.get("synthetic") is not False:
        raise ValueError("real provider calibration evidence is required")
    load = reports["load"]
    if (load.get("status") != "passed" or load.get("contexts") != 20
            or load.get("runs_per_context") != 5 or load.get("completed_runs") != 100):
        raise ValueError("required load evidence is incomplete")
    fault = reports["fault"]
    if fault.get("status") != "passed" or not _FAULTS <= set(fault.get("scenarios", ())):
        raise ValueError("fault recovery evidence is incomplete")
    if (reports["wheel"].get("status") != "passed"
            or reports["wheel"].get("installed_outside_checkout") is not True):
        raise ValueError("external wheel installation evidence is missing")
    if (reports["legacy"].get("status") != "passed"
            or not _hash(reports["legacy"].get("contract_matrix"))):
        raise ValueError("legacy compatibility evidence is missing")
    if reports["security"].get("status") != "approved":
        raise ValueError("security review is not approved")
    if reports["correctness"].get("status") != "accept":
        raise ValueError("correctness review is not accepted")
    handoff = reports["handoff"]
    if (handoff.get("status") != "passed" or handoff.get("operator_guide") is not True
            or handoff.get("s3geo_guide") is not True or handoff.get("rollback") is not True):
        raise ValueError("handoff and rollback evidence is incomplete")
    if handoff.get("host_matrix_release_targets_verified") is not True:
        raise ValueError("release target host acceptance evidence is incomplete")
    return {"schema_version": 1, "ready": True, "evidence_count": len(required),
            "manifest_hash": manifest_hash}


def _hash(value):
    return (isinstance(value, str) and len(value) == 64
            and all(char in "0123456789abcdef" for char in value))


def _verify_report_artifact(root: Path, name: str, report: Mapping[str, Any],
                            public_key_bytes: bytes):
    relative = report.get("artifact_path") if isinstance(report, Mapping) else None
    expected_hash = report.get("artifact_sha256") if isinstance(report, Mapping) else None
    if not isinstance(relative, str) or not _hash(expected_hash):
        raise ValueError(f"{name} evidence artifact reference is missing")
    path = (root / relative).resolve()
    if root not in path.parents or not path.is_file():
        raise ValueError(f"{name} evidence artifact is unavailable")
    max_artifact_bytes = 5 * 1024 * 1024
    fd = os.open(path, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0))
    try:
        opened = os.fstat(fd)
        if not stat.S_ISREG(opened.st_mode):
            raise ValueError(f"{name} evidence artifact must be a regular file")
        if opened.st_size > max_artifact_bytes:
            raise ValueError(f"{name} evidence artifact exceeds size limit")
        with os.fdopen(fd, "rb", closefd=False) as artifact_file:
            payload = artifact_file.read(max_artifact_bytes + 1)
        if len(payload) > max_artifact_bytes:
            raise ValueError(f"{name} evidence artifact exceeds size limit")
    finally:
        os.close(fd)
    if hashlib.sha256(payload).hexdigest() != expected_hash:
        raise ValueError(f"{name} evidence artifact hash mismatch")
    try:
        artifact = json.loads(payload)
    except (ValueError, UnicodeDecodeError) as exc:
        raise ValueError(f"{name} evidence artifact is invalid JSON") from exc
    expected = {key: value for key, value in report.items()
                if key not in {"artifact_path", "artifact_sha256"}}
    if artifact != expected:
        raise ValueError(f"{name} evidence artifact does not match report")
    signature = artifact.get("attestation_ed25519_signature")
    signed_payload = {key: value for key, value in artifact.items()
                      if key != "attestation_ed25519_signature"}
    canonical = json.dumps(signed_payload, sort_keys=True, separators=(",", ":"),
                          ensure_ascii=False).encode()
    if not isinstance(signature, str) or not re.fullmatch(r"[0-9a-fA-F]{128}", signature):
        raise ValueError(f"{name} evidence lacks a valid trusted attestation")
    try:
        Ed25519PublicKey.from_public_bytes(public_key_bytes).verify(
            bytes.fromhex(signature), canonical
        )
    except (ValueError, InvalidSignature) as exc:
        raise ValueError(f"{name} evidence lacks a valid trusted attestation") from exc


def validate_handoff_manifest(manifest: Mapping[str, Any]) -> dict:
    if not isinstance(manifest, Mapping) or manifest.get("schema_version") != 1:
        raise ValueError("unsupported handoff manifest")
    enabled = manifest.get("enabled_domains")
    verified = manifest.get("verified_domains")
    if not isinstance(enabled, Mapping) or not isinstance(verified, list):
        raise ValueError("domain status is incomplete")
    if any(value is True and name not in verified for name, value in enabled.items()):
        raise ValueError("unverified domain is marked enabled")
    if not isinstance(manifest.get("limits"), list) or not manifest["limits"]:
        raise ValueError("active limits must be documented")
    host_matrix = manifest.get("host_matrix")
    if not isinstance(host_matrix, Mapping) or not host_matrix:
        raise ValueError("host matrix is required")
    release_targets = []
    for host, row in host_matrix.items():
        if (not isinstance(host, str) or not host.strip() or not isinstance(row, Mapping)
                or type(row.get("release_target")) is not bool):
            raise ValueError("host matrix row is invalid")
        status = row.get("status")
        if status not in {"verified", "pending", "blocked", "not_applicable"}:
            raise ValueError("host matrix status is invalid")
        if status == "verified":
            if not isinstance(row.get("evidence_ref"), str) or not row["evidence_ref"].strip():
                raise ValueError("verified host evidence reference is required")
        elif not isinstance(row.get("reason"), str) or not row["reason"].strip():
            raise ValueError("host matrix reason is required")
        if row["release_target"]:
            release_targets.append(status == "verified")
    if not release_targets:
        raise ValueError("host matrix must identify a release target")
    flags = manifest.get("feature_flags")
    if not isinstance(flags, Mapping) or not flags:
        raise ValueError("feature flags are missing")
    kill_switch = manifest.get("kill_switch")
    if not isinstance(kill_switch, str) or not kill_switch.strip():
        raise ValueError("kill switch is missing")
    rollback = manifest.get("rollback")
    if not isinstance(rollback, Mapping) or not all(
        isinstance(rollback.get(key), str) and rollback[key].strip()
        for key in ("procedure", "owner")
    ):
        raise ValueError("rollback procedure and owner are required")
    docs = manifest.get("docs")
    if not isinstance(docs, Mapping) or not all(
        isinstance(docs.get(key), str) and docs[key].strip() for key in ("operator", "s3geo")
    ):
        raise ValueError("operator and S3Geo guides are required")
    return {"schema_version": 1, "complete": True,
            "enabled_domains": sorted(name for name, value in enabled.items() if value is True),
            "verified_domains": sorted(verified),
            "release_targets_verified": all(release_targets)}
