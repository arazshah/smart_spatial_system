"""Request-local execution constraints; not user or tenant authentication."""

from contextvars import ContextVar

# None preserves self-hosted behavior. A host policy preauthorizes explicit
# runtime requests only; LLM inference must not elevate query.execute to it.
explicit_runtime_only: ContextVar[bool] = ContextVar("explicit_runtime_only", default=False)
