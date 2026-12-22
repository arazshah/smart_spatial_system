"""Fail-closed authorization and provider projection policy primitives."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class AuthorizationDecision:
    allowed: bool
    reason: str


class AdaptiveAuthorizer:
    """Authorize using server-resolved principal/scope grants, never request headers."""

    def __init__(self, grants, *, resource_policy=None):
        # grants: principal -> scope -> actions; immutable snapshot per request.
        self._grants = grants
        self._resource_policy = resource_policy

    def authorize(self, principal: str | None, scope: str | None, action: str,
                  resource: str | None = None) -> AuthorizationDecision:
        if not principal or not scope or action not in {
            "read", "execute", "resume", "probe", "cancel", "export", "provider"
        }:
            return AuthorizationDecision(False, "invalid_or_missing_identity")
        actions = self._grants.get(principal, {}).get(scope, ())
        if action not in actions:
            return AuthorizationDecision(False, "grant_missing")
        if resource is not None:
            if self._resource_policy is None or not self._resource_policy(
                principal, scope, action, resource
            ):
                return AuthorizationDecision(False, "resource_grant_missing")
        return AuthorizationDecision(True, "granted")


def project_provider_data(packet: dict, policy: dict) -> dict:
    """Filter provider payload to approved fields and reject disallowed destinations."""
    if not isinstance(packet, dict) or not isinstance(policy, dict):
        raise ValueError("provider policy and packet must be objects")
    if policy.get("enabled") is not True:
        raise PermissionError("provider use disabled")
    allowlist = policy.get("field_allowlist")
    if not isinstance(allowlist, (list, tuple)) or any(not isinstance(key, str) for key in allowlist):
        raise ValueError("provider field allowlist required")
    allowed_regions = policy.get("regions")
    destination = policy.get("destination_region")
    if not isinstance(allowed_regions, (list, tuple)) or not allowed_regions or not isinstance(destination, str):
        raise PermissionError("provider residency policy is incomplete")
    if destination not in allowed_regions:
        raise PermissionError("provider destination violates residency policy")
    return {key: packet[key] for key in allowlist if key in packet}
