"""Private object storage primitives with immutable checksummed objects."""

from __future__ import annotations

import hashlib
from datetime import datetime, timezone


class ObjectArtifactStore:
    """S3-compatible client adapter; bucket policy and credentials belong to host."""

    def __init__(self, client, bucket: str, *, scope_id: str, prefix: str = "adaptive-artifacts"):
        if (not bucket or not scope_id or not prefix or prefix.startswith("/")
                or ".." in prefix.split("/") or "/" in scope_id):
            raise ValueError("invalid private artifact location")
        self.client = client
        self.bucket = bucket
        self.scope_id = scope_id
        self.prefix = prefix.rstrip("/") + "/" + scope_id + "/"

    def put(self, payload: bytes) -> dict:
        if not isinstance(payload, bytes):
            raise TypeError("artifact payload must be bytes")
        digest = hashlib.sha256(payload).hexdigest()
        key = f"{self.prefix}{digest}"
        try:
            self.client.put_object(
                Bucket=self.bucket,
                Key=key,
                Body=payload,
                Metadata={"sha256": digest},
                IfNoneMatch="*",
            )
        except Exception:
            # A concurrent/retried immutable put is successful only if the
            # existing object independently proves identical content.
            try:
                existing = self.client.head_object(Bucket=self.bucket, Key=key)
            except Exception:
                raise
            metadata = existing.get("Metadata") or {}
            if metadata.get("sha256") != digest or existing.get("ContentLength") != len(payload):
                raise ValueError("existing object failed integrity verification") from None
        return {"bucket": self.bucket, "scope_id": self.scope_id, "key": key,
                "sha256": digest, "size_bytes": len(payload)}

    def get(self, manifest: dict) -> bytes:
        if (manifest.get("bucket") != self.bucket or manifest.get("scope_id") != self.scope_id
                or not manifest.get("key", "").startswith(self.prefix)):
            raise ValueError("artifact scope mismatch")
        response = self.client.get_object(Bucket=self.bucket, Key=manifest["key"])
        payload = response["Body"].read()
        if (
            len(payload) != manifest.get("size_bytes")
            or hashlib.sha256(payload).hexdigest() != manifest.get("sha256")
        ):
            raise ValueError("artifact integrity failure")
        return payload

    def cleanup_orphans(self, live_hashes, *, retention_seconds: float, now=None):
        cutoff = (datetime.now(timezone.utc).timestamp() if now is None else now) - retention_seconds
        live = set(live_hashes)
        removed = []
        token = None
        while True:
            options = {"Bucket": self.bucket, "Prefix": self.prefix}
            if token:
                options["ContinuationToken"] = token
            page = self.client.list_objects_v2(**options)
            for item in page.get("Contents", []):
                digest = item["Key"][len(self.prefix):]
                modified = item.get("LastModified")
                if (len(digest) == 64 and digest not in live and modified is not None
                        and modified.timestamp() < cutoff):
                    self.client.delete_object(Bucket=self.bucket, Key=item["Key"])
                    removed.append(digest)
            if not page.get("IsTruncated"):
                break
            token = page.get("NextContinuationToken")
            if not token:
                raise ValueError("object listing continuation token missing")
        return removed
