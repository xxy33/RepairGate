"""Add a generic Dockerfile to every auxiliary task directory.

The image installs a superset of the Python deps used by the 4 families:
pandas, openpyxl, pdfplumber, python-docx, python-pptx, lxml, pyyaml, etc.
The pytest_outputs.py for each task imports only what it needs.

Run:
    python -m libs.repairgate.data_construction.add_dockerfiles \
        --root test_tasks_auxiliary
"""

from __future__ import annotations

import argparse
from pathlib import Path

DOCKERFILE = """FROM skillevlove/harbor-cli-openhands:ubuntu24.04

ENV DEBIAN_FRONTEND=noninteractive

# Base image already has python3 + pip; only install Python packages on top.
RUN pip3 install --break-system-packages --no-cache-dir \\
    numpy==2.1.3 \\
    pandas==2.2.3 \\
    openpyxl==3.1.5 \\
    pdfplumber==0.11.4 \\
    pypdf==5.1.0 \\
    python-docx==1.1.2 \\
    python-pptx==1.0.2 \\
    lxml==5.3.0 \\
    beautifulsoup4==4.12.3 \\
    pyyaml==6.0.2 \\
    pytest==8.4.1 \\
    pytest-json-ctrf==0.3.5

WORKDIR /root

COPY data/ /root/
"""


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--root", type=Path, default=Path("test_tasks_auxiliary"))
    p.add_argument("--force", action="store_true")
    args = p.parse_args(argv)

    added = 0
    skipped = 0
    for task_toml in args.root.rglob("task.toml"):
        env_dir = task_toml.parent / "environment"
        env_dir.mkdir(parents=True, exist_ok=True)
        dockerfile = env_dir / "Dockerfile"
        if dockerfile.exists() and not args.force:
            skipped += 1
            continue
        dockerfile.write_text(DOCKERFILE, encoding="utf-8")
        added += 1
    print(f"Added Dockerfile to {added} tasks; skipped {skipped} (already present).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
