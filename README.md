# AI Secure Code Interpreter

A **Streamlit** app that turns a natural-language task into **Python**, runs **static checks**, executes the snippet in a **restricted in-process sandbox**, and runs **LLM-generated tests** with per-case pass/fail. Code generation uses **DSPy** with an **OpenAI**-compatible model.

> **Security note:** This is **not** a kernel-level or container sandbox. Code runs via `exec()` in the Streamlit server process with a **limited `__builtins__`** map and import policy. Use only with trusted operators and in controlled environments.

---

## Features

- **DSPy pipelines** — `CodeGenerator` and `TestCaseGenerator` signatures with configurable LM.
- **RLM-style retry loop** — If execution or validation fails, feedback is sent back to the generator (up to `MAX_RLM_ITERATIONS` in `config.py`).
- **Preflight validation** — AST-based denied imports, blocked patterns, and clear **“Code blocked before execution”** messages with policy id/version.
- **Sandbox execution** — Restricted globals; stdout capture; structured **“How it ran”** pipeline in the UI.
- **Automatic tests** — Generated `test_*` functions; assert-by-assert runs when a test body is assert-only.
- **Non-Python requests** — If the user asks for Java, C++, etc., the model can return a **reference snippet (not executed)** plus an **execution disclaimer**; only **Python** is run here.
- **Policy metadata** — `metadata/metadata_generator.py` exposes policy and `execution_runtime` hints to the model.

Optional: if **pandas** is installed, the test results table renders as a dataframe (otherwise a simple list UI is used).

---

## Requirements

- **Python 3.10+** (3.11 recommended; matches metadata version hint)
- An **OpenAI API key** (or compatible setup expected by `dspy.LM` / LiteLLM for your chosen model)

---

## Quick start

```bash
git clone <your-repo-url>
cd "AI Secure Code Interpreter"

python -m venv .venv
# Windows
.venv\Scripts\activate
# macOS / Linux
# source .venv/bin/activate

pip install -r requirements.txt
# Optional, for nicer test tables:
# pip install pandas

copy .env.example .env   # Windows — or: cp .env.example .env
# Edit .env and set OPENAI_API_KEY

streamlit run app.py
```

Open the URL shown in the terminal (usually `http://localhost:8501`).

---

## Environment variables

Create a `.env` file in the project root (see `.env.example`). Variables are loaded by `utils/llm_config.py`.

| Variable | Required | Description |
|----------|----------|-------------|
| `OPENAI_API_KEY` | Yes | API key for the OpenAI provider (used by DSPy’s LM). |
| `OPENAI_MODEL` | No | Model id, default `gpt-4o-mini`. If the value has no `/`, it is prefixed with `openai/` for LiteLLM. |

**Do not commit `.env`** or real API keys. Add `.env` to `.gitignore` (included in this repo). If a key was ever committed, **rotate it** in the provider dashboard.

Other keys in a local `.env` (e.g. `SANDBOX_TIMEOUT`) may be reserved for future use; iteration limits are currently defined in `config.py` unless you wire env vars yourself.

---

## Project layout

```
├── app.py                      # Streamlit UI
├── config.py                   # Policy id/version, denied imports, allowed builtins, RLM iterations
├── requirements.txt
├── metadata/
│   └── metadata_generator.py   # Structured hints + policy for the generator
├── dspy_modules/
│   ├── code_generator.py       # DSPy signature: Python + optional reference language fields
│   └── testcase_generator.py   # DSPy-generated tests
├── rlm/
│   └── rlm_engine.py           # Orchestrates generate → run → test
├── sandbox/
│   ├── validator.py            # AST + pattern preflight
│   └── sandbox_runner.py       # exec(), test runner, error formatting
└── utils/
    └── llm_config.py           # dotenv + dspy.LM factory
```

---

## How it works (high level)

1. User enters a task; **metadata** is built and stringified for the model.
2. **Code generator** returns `python_code` and optionally `execution_notice`, `reference_code_not_executed`, `reference_language` (for non-Python requests).
3. **Validator** runs before `exec()`: syntax, import policy, blocked substrings.
4. **Main code** runs in a namespace with **allowlisted builtins** only.
5. **Test generator** produces Python tests; **sandbox_runner** executes them with the same restrictions.

Open **Results → How it ran** for step-by-step traces; **Model policy** shows the JSON metadata passed to the generator.

---

## Customizing safety policy

- **`config.py`** — `DENIED_TOP_LEVEL_MODULES`, `BLOCKED_PATTERNS`, `ALLOWED_BUILTINS` (via `_ALLOWED_BUILTIN_NAMES`), `POLICY_ID` / `POLICY_VERSION`.
- **`sandbox/validator.py`** — Preflight message formatting and import walk logic.
- **`metadata/metadata_generator.py`** — Keep `restricted_modules` aligned with `DENIED_TOP_LEVEL_MODULES` (already sourced from config).

Tightening policy may break legitimate tasks (e.g. no `import math` unless you allow `__import__` / imports — current design uses a restricted builtin map; see code comments in `sandbox_runner.py`).

---

## Limitations

- **In-process execution** — Compromise of generated code can affect the Streamlit process host.
- **Not multi-language runtime** — Java/C++/etc. are reference-only when the model follows instructions; they are never executed.
- **LLM variability** — Signatures instruct behavior; add deterministic guards if you need hard guarantees.
- **`MAX_RLM_ITERATIONS`** — Capped retries; failures after the cap surface in the UI.

---

## License

Specify your license here (e.g. MIT, Apache-2.0) before publishing.

---

## Contributing

Issues and PRs welcome. Please avoid committing secrets; use `.env.example` only for templates.
