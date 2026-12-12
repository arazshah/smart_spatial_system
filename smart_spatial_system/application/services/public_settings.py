"""Public runtime projections shared by HTTP and system-status queries."""

from urllib.parse import urlsplit, urlunsplit


def safe_url(value):
    if not value:
        return None
    try:
        parsed = urlsplit(value)
        if parsed.scheme not in ("http", "https") or not parsed.hostname:
            return None
        host = parsed.hostname
        if ":" in host:
            host = f"[{host}]"
        if parsed.port:
            host += f":{parsed.port}"
        return urlunsplit((parsed.scheme, host, parsed.path, "", ""))
    except (ValueError, TypeError):
        return None


def public_llm(payload):
    allowed = (
        "provider",
        "fast_model",
        "strong_model",
        "default_model",
        "model",
        "temperature",
        "timeout_seconds",
        "api_key_configured",
        "ok",
        "status_code",
    )
    result = {
        key: payload[key]
        for key in allowed
        if key in payload and type(payload[key]) in (str, int, float, bool, type(None))
    }
    if "base_url" in payload:
        result["base_url"] = safe_url(payload["base_url"])
    return result


def public_runtime(payload):
    result = {"llm": public_llm(payload.get("llm") or {})}
    plugins = payload.get("plugins") or {}
    result["plugins"] = {
        key: plugins[key]
        for key in (
            "module_names",
            "plugin_ids",
            "capabilities",
            "capability_count",
            "enabled_capabilities",
            "enabled_capability_count",
            "disabled_plugin_ids",
        )
        if key in plugins
    }
    result["plugins"]["skipped_plugins"] = [
        {"module": item.get("module"), "error": "Plugin unavailable. Contact the server operator."}
        for item in plugins.get("skipped_plugins", [])
        if isinstance(item, dict)
    ]
    runtime = payload.get("runtime") or {}
    result["runtime"] = {
        key: runtime[key]
        for key in (
            "runtime_dir",
            "resolve_upload_refs_with_plugins",
            "raster_loader_plugin_module",
            "vector_loader_plugin_module",
        )
        if key in runtime
    }
    result["runtime_paths"] = {
        key: value
        for key, value in (payload.get("runtime_paths") or {}).items()
        if key in ("root", "uploads", "projects", "outputs", "reports", "cache")
        and isinstance(value, str)
    }
    return result
