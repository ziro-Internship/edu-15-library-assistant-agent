
"""Optional Langfuse tracing for the Library Assistant Agent."""

import logging
import os

logger = logging.getLogger(__name__)


def tracing_enabled() -> bool:
    """Return whether Langfuse credentials are configured."""
    return bool(
        os.getenv("LANGFUSE_PUBLIC_KEY", "").strip()
        and os.getenv("LANGFUSE_SECRET_KEY", "").strip()
    )


def build_trace_config(
    config: dict | None = None,
    *,
    run_name: str,
    tags: list[str] | None = None,
    metadata: dict | None = None,
) -> tuple[dict, bool]:
    """Add an optional Langfuse callback to a LangGraph config."""
    result = dict(config or {})

    result["run_name"] = run_name
    result["tags"] = list(result.get("tags", [])) + (tags or [])

    combined_metadata = dict(result.get("metadata", {}))
    combined_metadata.update(metadata or {})
    result["metadata"] = combined_metadata

    if not tracing_enabled():
        return result, False

    try:
        from langfuse.langchain import CallbackHandler

        handler = CallbackHandler()
    except ImportError as exc:
        raise RuntimeError(
            "Langfuse credentials are configured, but the SDK is not "
            "installed. Run: python -m pip install -r requirements.txt"
        ) from exc

    callbacks = list(result.get("callbacks", []))
    callbacks.append(handler)
    result["callbacks"] = callbacks

    return result, True


def flush_traces() -> None:
    """Flush buffered Langfuse events without disrupting the application."""
    if not tracing_enabled():
        return

    try:
        from langfuse import get_client

        get_client().flush()
    except Exception:
        logger.exception("Could not flush Langfuse traces.")
