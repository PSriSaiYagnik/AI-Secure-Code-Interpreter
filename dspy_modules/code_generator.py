import dspy

from utils.llm_config import build_dspy_lm


class CodeGenerator(dspy.Signature):
    """Generate Python for a task in an app that ONLY validates and executes Python in-process.

    Always produce runnable `python_code` that solves the task (standard library only if imports are
    needed; follow any sandbox hints in metadata).

    If the user explicitly asks for another language (Java, C++, C, JavaScript, TypeScript, Go, Rust,
    Kotlin, Swift, C#, Ruby, etc.):
    - Set `execution_notice` to a short, honest message (2–6 sentences): this application does not
      compile or run that language; only Python is checked and executed here; the snippet in
      `reference_code_not_executed` was never run, validated, or sandboxed; the Python below is what
      actually runs in this app. Do not imply the other language was executed.
    - Set `reference_code_not_executed` to a complete program in the requested language. The first
      line must be a comment in that language stating it is NOT executed in this app (e.g. Java:
      // NOT EXECUTED IN THIS APP — REFERENCE ONLY).
    - Set `reference_language` to a `st.code` language tag: java, cpp, c, javascript, typescript, go,
      rust, kotlin, swift, csharp, ruby, or text.

    If the user did not request a non-Python language, set all three of `execution_notice`,
    `reference_code_not_executed`, and `reference_language` to exactly NONE (uppercase).
    """

    task: str = dspy.InputField()
    metadata: str = dspy.InputField()
    previous_feedback: str = dspy.InputField()
    execution_notice: str = dspy.OutputField(
        desc="NONE or a clear Python-only / not-executed disclaimer when another language was requested.",
    )
    reference_code_not_executed: str = dspy.OutputField(
        desc="NONE or full reference program in the requested language; never executed here.",
    )
    reference_language: str = dspy.OutputField(
        desc="NONE or a syntax-highlighting tag: java, cpp, javascript, go, rust, kotlin, csharp, text, …",
    )
    python_code: str = dspy.OutputField(
        desc="Runnable Python only; this is what the sandbox executes.",
    )


class CodeGeneratorModule:
    def __init__(self) -> None:
        self.generator = dspy.Predict(CodeGenerator)

    def generate(self, task: str, metadata: str, feedback: str = "") -> dict[str, str]:
        result = self.generator(
            task=task,
            metadata=metadata,
            previous_feedback=feedback,
            lm=build_dspy_lm(),
        )
        return {
            "python_code": (result.python_code or "").strip(),
            "execution_notice": (result.execution_notice or "").strip(),
            "reference_code_not_executed": (result.reference_code_not_executed or "").strip(),
            "reference_language": (result.reference_language or "").strip().lower(),
        }
