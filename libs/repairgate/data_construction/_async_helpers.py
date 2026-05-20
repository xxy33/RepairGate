"""Shared async helpers for concurrent Anthropic API calls.

All scale-up modules use AsyncAnthropic + asyncio.Semaphore(concurrency) to
issue up to ``concurrency`` parallel requests. Each call is fault-tolerant:
exceptions are caught and logged but do not stop the batch.
"""

from __future__ import annotations

import asyncio
from typing import Any, Awaitable, Callable, TypeVar

T = TypeVar("T")


async def run_with_concurrency(
    tasks: list[Callable[[], Awaitable[T | None]]],
    *,
    concurrency: int = 10,
    progress_every: int = 20,
    label: str = "tasks",
) -> list[T]:
    """Run a list of zero-arg coroutine factories with bounded concurrency.

    Returns the list of non-None results (failed coroutines that returned None
    are silently dropped; callers should log failures inside the coroutine).
    """
    sem = asyncio.Semaphore(concurrency)
    results: list[T] = []
    done = 0
    total = len(tasks)
    lock = asyncio.Lock()

    async def wrap(factory):
        nonlocal done
        async with sem:
            try:
                r = await factory()
            except Exception as exc:  # safety net; coroutines should log internally
                r = None
                print(f"  EXC in {label}: {type(exc).__name__}: {exc}", flush=True)
            async with lock:
                done += 1
                if r is not None:
                    results.append(r)
                if done % progress_every == 0 or done == total:
                    print(f"  progress: {done}/{total} ({label})", flush=True)
        return r

    await asyncio.gather(*[wrap(f) for f in tasks])
    return results
