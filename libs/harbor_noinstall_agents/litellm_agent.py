"""LiteLLMAgent: minimal agent harness using LiteLLM (OpenAI-compatible chat completions).

Built to drive a locally-served vLLM model on Qwen3.5-9B (or any OpenAI-compatible
endpoint). All bundled SkillFlow CLIs (Claude Code, Codex, Qwen Code, Kimi)
hardcode their provider's specific endpoint and cannot be redirected at a
self-hosted model. This agent uses LiteLLM (which the SkillFlow patcher already
uses) so we can reach any OpenAI-compatible /v1/chat/completions endpoint
configured via api_base + api_key.

Tools (one per response, matched by parser):
  <bash><command>...</command></bash>
  <write><path>...</path><content>...</content></write>
  <read><path>...</path></read>
  <done><message>...</message></done>

Returns: writes results into the supplied AgentContext (n_input/output_tokens,
cost_usd, metadata) per harbor BaseAgent contract.
"""

from __future__ import annotations

import asyncio
import json
import os
import re
import shlex
import time
from pathlib import Path
from typing import Any

from harbor.agents.base import BaseAgent
from harbor.environments.base import BaseEnvironment
from harbor.models.agent.context import AgentContext


SYSTEM_PROMPT = """You are a coding agent inside a Linux sandbox. Solve the user's task by running commands.

Available tools (output ONE per response, in this exact format):

<bash>
<command>any shell command</command>
</bash>

<write>
<path>/absolute/path/to/file</path>
<content>
... full file content ...
</content>
</write>

<read>
<path>/absolute/path/to/file</path>
</read>

<done>
<message>brief summary of what you accomplished</message>
</done>

Rules:
- Output exactly ONE tool call per response. Do not output text outside tool tags.
- Wait for the tool result before issuing the next call.
- Use <done> when the task's required output file exists and looks correct.
- Be concise. Do not waste tokens on long explanations.
- If skills are loaded in <available_skills>, follow them carefully."""


_TOOL_RE = re.compile(
    # Allow Qwen3's tendency to close tools with </function>
    r"<(bash|write|read|done)>(.*?)</(?:\1|function)>",
    re.DOTALL,
)
_THINK_END_RE = re.compile(r"</think>")


def _strip_thinking(text: str) -> str:
    """Remove Qwen3-thinking-style reasoning that appears before </think>.

    Qwen3 thinking models emit reasoning text immediately followed by </think>
    (the opening <think> tag is implicit). We drop everything up to and
    including the LAST </think> so the post-thinking action is what gets parsed.
    """
    matches = list(_THINK_END_RE.finditer(text))
    if not matches:
        return text
    last = matches[-1]
    return text[last.end():]


def _parse_tool_call(text: str) -> tuple[str, dict[str, str]] | None:
    """Extract the FIRST tool call from model output (after thinking strip)."""
    text = _strip_thinking(text)
    m = _TOOL_RE.search(text)
    if not m:
        return None
    tool, body = m.group(1), m.group(2)
    fields: dict[str, str] = {}
    for fm in re.finditer(r"<(\w+)>(.*?)</\1>", body, re.DOTALL):
        fields[fm.group(1)] = fm.group(2).strip()
    if tool == "bash" and "command" not in fields:
        fields["command"] = body.strip()
    elif tool == "read" and "path" not in fields:
        fields["path"] = body.strip()
    return tool, fields


class LiteLLMAgent(BaseAgent):
    """Agent that uses LiteLLM chat completions (works with any OpenAI-compatible endpoint)."""

    @staticmethod
    def name() -> str:
        return "litellm-agent"

    def version(self) -> str:
        return "0.1.0"

    def __init__(
        self,
        model_name: str,
        logs_dir: Path,
        api_base: str | None = None,
        api_key: str | None = None,
        max_steps: int = 30,
        max_response_tokens: int = 2048,
        temperature: float = 0.6,
        skills_dir: str | None = None,
        **kwargs,
    ):
        super().__init__(model_name=model_name, logs_dir=logs_dir, **kwargs)
        self._api_base = api_base or os.environ.get("OPENAI_API_BASE") or os.environ.get("OPENAI_BASE_URL")
        self._api_key = api_key or os.environ.get("OPENAI_API_KEY") or "EMPTY"
        self._max_steps = int(max_steps)
        self._max_response_tokens = int(max_response_tokens)
        self._temperature = float(temperature)
        self._skills_dir = skills_dir
        self._token_in = 0
        self._token_out = 0
        self._cost = 0.0

    async def setup(self, environment: BaseEnvironment) -> None:
        (self.logs_dir / "setup").mkdir(parents=True, exist_ok=True)
        (self.logs_dir / "setup" / "mode.txt").write_text(
            f"litellm-agent: model={self.model_name}, api_base={self._api_base}\n",
            encoding="utf-8",
        )

    async def run(
        self,
        instruction: str,
        environment: BaseEnvironment,
        context: AgentContext,
    ) -> None:
        import litellm

        skills_block = self._format_skills_block()
        user_first = (
            (skills_block + "\n\n" if skills_block else "")
            + f"# Task\n{instruction}"
        )
        messages: list[dict[str, str]] = [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": user_first},
        ]

        trajectory: list[dict[str, Any]] = [
            {"source": "user", "message": user_first[:2000]}
        ]
        agent_log_path = self.logs_dir / "litellm_agent.txt"
        agent_log_path.parent.mkdir(parents=True, exist_ok=True)
        f_log = agent_log_path.open("w", encoding="utf-8")

        start = time.time()
        for step in range(self._max_steps):
            try:
                resp = await asyncio.to_thread(
                    litellm.completion,
                    model=self.model_name,
                    messages=messages,
                    api_base=self._api_base,
                    api_key=self._api_key,
                    temperature=self._temperature,
                    max_tokens=self._max_response_tokens,
                    drop_params=True,
                )
            except Exception as e:
                trajectory.append({"source": "error", "message": f"LLM call failed: {e}"})
                f_log.write(f"[step {step}] LLM ERROR: {e}\n")
                break

            choice = resp["choices"][0]
            assistant_msg = choice["message"]["content"] or ""
            usage = resp.get("usage") or {}
            self._token_in += int(usage.get("prompt_tokens", 0) or 0)
            self._token_out += int(usage.get("completion_tokens", 0) or 0)
            try:
                self._cost += float(getattr(resp, "_hidden_params", {}).get("response_cost") or 0.0)
            except Exception:
                pass

            messages.append({"role": "assistant", "content": assistant_msg})
            f_log.write(f"\n--- step {step} assistant ---\n{assistant_msg}\n")

            tool_call = _parse_tool_call(assistant_msg)
            if not tool_call:
                trajectory.append({"source": "agent", "message": assistant_msg[:500]})
                messages.append(
                    {
                        "role": "user",
                        "content": "Please respond with exactly one tool call (<bash>, <write>, <read>, or <done>).",
                    }
                )
                continue

            tool, fields = tool_call
            trajectory.append(
                {
                    "source": "agent",
                    "message": "(tool use)",
                    "tool_calls": [{"name": tool, "arguments": str(fields)[:300]}],
                }
            )

            if tool == "done":
                f_log.write(f"\n--- step {step} done ---\n{fields.get('message','')}\n")
                break

            obs = await self._exec_tool(tool, fields, environment)
            trajectory[-1]["observation"] = obs[:1500]
            messages.append(
                {"role": "user", "content": f"<tool_result tool=\"{tool}\">\n{obs[:8000]}\n</tool_result>"}
            )
            f_log.write(f"\n--- step {step} {tool} obs ---\n{obs[:1500]}\n")

        f_log.close()

        # Write SkillFlow-compatible trajectory.json
        traj_path = self.logs_dir / "trajectory.json"
        with traj_path.open("w") as f:
            json.dump({"steps": trajectory}, f, ensure_ascii=False, default=str, indent=2)

        # Populate AgentContext
        context.n_input_tokens = self._token_in
        context.n_output_tokens = self._token_out
        context.cost_usd = self._cost
        context.metadata = {
            "wall_time_s": time.time() - start,
            "steps": len(trajectory),
            "agent": "litellm-agent",
            "api_base": self._api_base,
        }

    def _format_skills_block(self) -> str:
        if not self._skills_dir:
            return ""
        sd = Path(self._skills_dir)
        if not sd.exists():
            return ""
        chunks: list[str] = []
        for skill_md in sorted(sd.rglob("SKILL.md")):
            chunks.append(f"### {skill_md.parent.name}\n{skill_md.read_text(errors='ignore')[:4000]}")
        if not chunks:
            return ""
        return "<available_skills>\n" + "\n\n".join(chunks) + "\n</available_skills>"

    async def _exec_tool(self, tool: str, fields: dict[str, str], environment: BaseEnvironment) -> str:
        if tool == "bash":
            cmd = fields.get("command", "")
            r = await environment.exec(command=cmd, timeout_sec=180)
            out = (r.stdout or "")[:6000]
            err = (r.stderr or "")[:1000]
            return f"exit={r.return_code}\n{out}" + (f"\nstderr: {err}" if err else "")
        if tool == "read":
            path = fields.get("path", "")
            cmd = f"head -c 30000 {shlex.quote(path)}"
            r = await environment.exec(command=cmd)
            return r.stdout or ""
        if tool == "write":
            path = fields.get("path", "")
            content = fields.get("content", "")
            r = await environment.exec(
                command=f"cat > {shlex.quote(path)} <<'__SF_EOF__'\n{content}\n__SF_EOF__",
            )
            if r.return_code == 0:
                return f"wrote {len(content)} bytes to {path}"
            return f"write failed: {r.stderr}"
        return f"unknown tool: {tool}"
