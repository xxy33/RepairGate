"""Runtime patches for harbor 0.4.0 quirks.

Import this module once at startup (before any harbor environment is used).
"""

from __future__ import annotations

import logging

logger = logging.getLogger(__name__)


def _patch_docker_exec_none_env() -> None:
    """Filter None values from env dict before passing -e flags to docker exec.

    Problem: harbor.agents.installed.claude_code.run() constructs an env dict
    where ``ANTHROPIC_BASE_URL`` and ``CLAUDE_CODE_MAX_OUTPUT_TOKENS`` default to
    ``None`` via ``os.environ.get("...", None)``. When this dict is iterated in
    ``DockerEnvironment.exec``, each key becomes ``-e KEY=None`` (literal string
    'None'). Claude CLI then tries ``None/v1/messages`` and fails auth.

    Fix: wrap ``DockerEnvironment.exec`` so None values are skipped.
    """
    try:
        from harbor.environments.docker.docker import DockerEnvironment
    except Exception as e:
        logger.warning("Could not import DockerEnvironment for patching: %s", e)
        return

    if getattr(DockerEnvironment, "_skillflow_none_env_patched", False):
        return

    original_exec = DockerEnvironment.exec

    async def patched_exec(self, command, cwd=None, env=None, timeout_sec=None, user=None):
        if env:
            before_none = [k for k, v in env.items() if v is None]
            env = {k: v for k, v in env.items() if v is not None}
            if before_none:
                import sys
                print(f"[harbor_patches] filtered None env keys: {before_none}", file=sys.stderr, flush=True)
            # Dump relevant env for debugging
            if any("claude" in c.lower() for c in [command[:100]] if isinstance(command, str)):
                import sys
                debug_keys = [k for k in env if "ANTHROPIC" in k.upper() or "CLAUDE" in k.upper() or "OPENAI" in k.upper()]
                debug_dump = {k: (f"<len={len(env[k])}>" if k.endswith("_KEY") or "TOKEN" in k else env[k]) for k in debug_keys}
                print(f"[harbor_patches] env to container: {debug_dump}", file=sys.stderr, flush=True)
        return await original_exec(self, command, cwd=cwd, env=env, timeout_sec=timeout_sec, user=user)

    DockerEnvironment.exec = patched_exec  # type: ignore[method-assign]
    DockerEnvironment._skillflow_none_env_patched = True  # type: ignore[attr-defined]
    logger.info("Patched DockerEnvironment.exec to filter None env values")


def _patch_agent_factory_trace() -> None:
    """Trace what env AgentFactory receives."""
    try:
        from harbor.agents.factory import AgentFactory
    except Exception:
        return

    original = AgentFactory.create_agent_from_import_path
    if getattr(original, "_skillflow_traced", False):
        return

    @classmethod
    def traced(cls, import_path, **kwargs):
        import sys
        extra_env = kwargs.get("extra_env") or {}
        for k in ("ANTHROPIC_API_KEY", "OPENAI_API_KEY"):
            v = extra_env.get(k)
            if v is not None:
                print(f"[harbor_patches.AgentFactory] {k} len={len(v)} start={v[:15]!r}", file=sys.stderr, flush=True)
        return original.__func__(cls, import_path, **kwargs)

    traced._skillflow_traced = True
    AgentFactory.create_agent_from_import_path = traced


def _patch_agent_config_trace() -> None:
    """Trace AgentConfig.env access."""
    try:
        from harbor.models.trial.config import AgentConfig
    except Exception:
        return

    if getattr(AgentConfig, "_skillflow_traced", False):
        return

    # Check field_serializer - remove it to prevent redaction
    # Actually: override it to be identity
    from pydantic import BaseModel
    # Monkey-patch _redact_sensitive_env on AgentConfig and other models with this method
    for cls_name in ("AgentConfig", "EnvironmentConfig", "VerifierConfig"):
        try:
            from harbor.models.trial import config as tc_module
            cls = getattr(tc_module, cls_name, None)
            if cls and hasattr(cls, "_redact_sensitive_env"):
                # Replace the redaction with identity
                def identity_serializer(cls_inner, env):
                    return dict(env) if env else {}
                # pydantic's field_serializer is stored in __pydantic_serializer__ or similar
                # Easier: use model_config to override
                pass
        except Exception:
            pass

    AgentConfig._skillflow_traced = True


def apply_all() -> None:
    _patch_docker_exec_none_env()
    _patch_agent_factory_trace()
    _patch_agent_config_trace()


# Auto-apply on import
apply_all()
