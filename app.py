import dspy
import streamlit as st

from metadata.metadata_generator import generate_metadata
from rlm.rlm_engine import RLMEngine
from utils.llm_config import build_dspy_lm


def _inject_styles() -> None:
    st.markdown(
        """
<style>
    .block-container {
        padding-top: 1.25rem;
        max-width: 1100px;
    }
    .hero-box {
        background: linear-gradient(135deg, rgba(99, 102, 241, 0.14) 0%, rgba(6, 182, 212, 0.1) 100%);
        border: 1px solid rgba(99, 102, 241, 0.28);
        border-radius: 16px;
        padding: 1.6rem 1.85rem;
        margin-bottom: 1.35rem;
    }
    .hero-box h1 {
        margin: 0 0 0.4rem 0;
        font-size: 1.85rem;
        font-weight: 700;
        letter-spacing: -0.03em;
        line-height: 1.2;
    }
    .hero-lead {
        margin: 0;
        font-size: 1.02rem;
        line-height: 1.55;
        opacity: 0.92;
    }
    button[kind="primary"] {
        border-radius: 10px;
        font-weight: 600;
    }
</style>
        """,
        unsafe_allow_html=True,
    )


def _is_none_sentinel(value: str | None) -> bool:
    s = (value or "").strip()
    return not s or s.upper() == "NONE"


def _reference_code_language(tag: str | None) -> str:
    t = (tag or "").strip().lower()
    aliases = {"js": "javascript", "ts": "typescript", "cs": "csharp"}
    t = aliases.get(t, t)
    allowed = frozenset(
        {
            "java",
            "cpp",
            "c",
            "javascript",
            "typescript",
            "go",
            "rust",
            "kotlin",
            "swift",
            "csharp",
            "ruby",
            "python",
            "text",
        }
    )
    if t in ("none", ""):
        return "text"
    return t if t in allowed else "text"


def _render_run_pipeline(heading: str, execution: dict) -> None:
    st.markdown(f"#### {heading}")
    details = execution.get("run_details")
    if not details:
        st.info("No execution trace available.")
        return

    st.write(details["execution_model"])

    st.markdown("**What happened (this run)**")
    for step in details.get("steps", []):
        name = step.get("name", "Step")
        info = step.get("info", "")
        if step.get("ok"):
            st.success(f"**{name}**\n\n{info}")
        else:
            st.error(f"**{name}**\n\n{info}")

    c1, c2 = st.columns(2)
    with c1:
        st.markdown("**Allowlisted builtins**")
        st.code(", ".join(details.get("allowed_builtins", [])), language="text")
    with c2:
        st.markdown("**Injected module globals**")
        inj = details.get("injected_globals") or {}
        lines = [f"{k} = {repr(v)}" for k, v in inj.items()]
        st.code("\n".join(lines), language="python")


st.set_page_config(
    page_title="Secure Code Interpreter",
    layout="wide",
    initial_sidebar_state="collapsed",
)

_inject_styles()

st.markdown(
    """
<div class="hero-box">
  <h1>AI Secure Code Interpreter</h1>
  <p class="hero-lead">
    Describe a programming task. The model generates <strong>Python only</strong> for execution here
    (Java, C++, etc. are never run—if you ask for another language, you may get a
    <strong>reference snippet</strong> labeled not executed). Code is validated and run in a
    <strong>restricted in-process sandbox</strong> (limited builtins, pattern checks). Generated tests
    are <strong>executed automatically</strong> as <strong>one row per <code>assert</code></strong> when a
    <code>test_*</code> body is only asserts (otherwise one row per function). Results show
    <strong>pass/fail per case</strong>. Open <strong>How it ran</strong> for the execution pipeline.
  </p>
</div>
    """,
    unsafe_allow_html=True,
)

task = st.text_area(
    "Your task",
    height=120,
    placeholder="e.g. Implement bubble sort and print a small example",
)

run = st.button("Generate & run in sandbox", type="primary", use_container_width=True)

if run:
    if not task or not task.strip():
        st.warning("Enter a task first.")
    else:
        metadata = generate_metadata()
        engine = RLMEngine()

        with st.status("Executing task in sandbox...", expanded=True) as status:
            with dspy.context(lm=build_dspy_lm()):
                result = engine.execute(task.strip(), str(metadata), status_logger=status.write)
            status.update(label="Process complete!", state="complete", expanded=False)

        tab_results, tab_pipeline, tab_policy = st.tabs(
            ["Results", "How it ran", "Model policy"]
        )

        with tab_results:
            notice = result.get("execution_notice") or ""
            ref_code = result.get("reference_code_not_executed") or ""
            ref_lang = result.get("reference_language") or ""

            if not _is_none_sentinel(notice):
                st.warning(notice)

            if not _is_none_sentinel(ref_code):
                st.subheader("Reference code (not executed)")
                st.caption(
                    "Not compiled, run, or tested in this app. Copy into your own toolchain. "
                    "Only **Python** below runs in the sandbox."
                )
                st.code(ref_code, language=_reference_code_language(ref_lang))

            st.subheader("Python (executed in sandbox)")
            st.code(result["code"], language="python")

            st.subheader("Execution output")
            ex = result["execution"]
            st.text(ex.get("output") or "")
            if ex.get("error"):
                st.error(ex["error"])

            st.subheader("Generated tests — verdict")
            tx = result["test_execution"]
            cases = tx.get("case_results") or []
            if cases:
                st.caption(
                    f"Ran **{len(cases)}** check(s). **Checked** shows the call/condition under test "
                    "(e.g. function + arguments); **Error** only on failure."
                )
                try:
                    import pandas as pd

                    table = pd.DataFrame(
                        [
                            {
                                "Case": c.get("name", ""),
                                "Result": "Pass" if c.get("ok") else "Fail",
                                "Checked": (c.get("checked") or "").strip(),
                                "Error": (
                                    (c.get("error") or "Failed (no message)").strip()
                                    if not c.get("ok")
                                    else ""
                                ),
                            }
                            for c in cases
                        ]
                    )
                    st.dataframe(table, use_container_width=True, hide_index=True)
                except Exception:
                    for c in cases:
                        chk = (c.get("checked") or "").strip()
                        if c.get("ok"):
                            st.success(
                                f"**{c.get('name')}** — pass"
                                + (f" — checked: `{chk}`" if chk else "")
                            )
                        else:
                            st.error(
                                f"**{c.get('name')}** — fail: `{c.get('error')}`"
                                + (f" (checked: `{chk}`)" if chk else "")
                            )

                any_fail = any(not c.get("ok") for c in cases)
                with st.expander(
                    "Per-case assertions / calls (source snippets)",
                    expanded=any_fail,
                ):
                    for c in cases:
                        src = (c.get("source") or "").strip()
                        if src:
                            st.markdown(f"**{c.get('name')}**")
                            st.code(src, language="python")

            if tx.get("success"):
                st.success(
                    "**Overall:** all listed cases passed."
                    if cases
                    else "**Overall:** tests completed with no uncaught exceptions."
                )
            else:
                oerr = (tx.get("error") or "").strip() or "See failed row(s) in the table above."
                st.error(f"**Overall:** failed or skipped — {oerr}")
            if tx.get("output"):
                st.caption("Stdout while running tests")
                st.text(tx["output"])

            st.subheader("Generated test cases (source)")
            st.code(result["tests"], language="python")

        with tab_pipeline:
            _render_run_pipeline("Main code", result["execution"])
            st.divider()
            _render_run_pipeline("Generated tests", result["test_execution"])

        with tab_policy:
            st.caption("Structured hints passed to the code generator for this run.")
            st.json(metadata)
