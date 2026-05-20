# Contributing to RepairGate

RepairGate is research code released alongside an EMNLP 2026 submission.
**It is not a long-term-maintained library.** Bug fixes and reproducibility
improvements are welcome; large feature additions will generally not be
merged — fork the repo instead and build on top of it.

---

## 1. Setting up a dev environment

**Prerequisites**

- Python 3.10 or newer (3.12 is what CI was run on)
- [`uv`](https://docs.astral.sh/uv/getting-started/installation/) (strongly preferred) or a plain `pip` + virtualenv

**Clone and install**

```bash
git clone <repo-url> RepairGate
cd RepairGate

# -- with uv (preferred) --
uv sync                          # installs main + dev dependencies
uv tool install 'harbor @ git+https://github.com/laude-institute/harbor.git'

# -- without uv --
pip install -e ".[dev]"          # if you expose a [dev] extra, otherwise:
pip install -e .
pip install ruff mypy pre-commit
```

**Secrets**

```bash
cp configs/secrets.env.example configs/secrets.env
# Edit configs/secrets.env and fill in at least ANTHROPIC_API_KEY.
# Do NOT commit configs/secrets.env — it is in .gitignore.
```

**SkillFlow task suite**

This repository does not redistribute the SkillFlow benchmark task definitions.
Follow the SkillFlow project's public data release instructions and place the
task directories under `test_tasks/`:

```bash
mkdir -p test_tasks
# Populate test_tasks/ with the SkillFlow benchmark families.
# See configs/*.yaml for the exact subdirectory names each config expects.
```

**Pre-commit hooks (optional but encouraged)**

```bash
uv run pre-commit install
```

---

## 2. Lint and type-check

The project uses `ruff` for formatting and linting, and `mypy` (strict) for
type-checking.

```bash
# Format
uv run ruff format .

# Lint
uv run ruff check .

# Type-check
uv run mypy .
```

There is no automated test suite — the "tests" are the end-to-end runner
experiments described in the paper. If you fix a bug, please include a brief
description of how you verified the fix in your PR description.

---

## 3. Issue and PR style

**Issues**

- One issue per problem. Include the reproduction template from the issue form.
- For paper-reproduction questions use the `reproduction_question` template
  rather than a generic bug report.

**Pull requests**

- Short and focused. One logical change per PR.
- If your change adds a non-trivial capability or modifies experimental
  methodology, add a brief design note in `findings/` explaining the motivation
  and expected impact (a markdown file, a few paragraphs is enough).
- Link the issue your PR addresses in the description.
- Run `ruff check .` and `ruff format --check .` before pushing; PRs with
  linting failures will not be merged.

---

## 4. Commit message conventions

We recommend [Conventional Commits](https://www.conventionalcommits.org/) but
do not enforce it. At minimum:

- Use the imperative mood in the subject line ("fix reward clipping" not "fixed
  reward clipping").
- Keep the subject under 72 characters.
- Reference the relevant issue number when applicable (`fixes #42`).

Suggested type prefixes: `fix`, `feat`, `refactor`, `docs`, `chore`.

---

## 5. Using Claude Code

A `CLAUDE.md` at the repository root gives Claude Code the full project
context. If you use Claude Code for development, it will be read automatically
on startup:

```bash
claude    # reads CLAUDE.md, understands the project
```

---

## 6. Scope and expectations

This is companion code for a conference paper, not a product:

- Security vulnerabilities and reproducibility bugs will be addressed quickly.
- Other bug fixes are welcome if they come with a clear description.
- New features that go significantly beyond what the paper describes belong in
  a fork rather than a PR here.
- We cannot guarantee response times on issues or PRs after the paper's review
  cycle closes.
