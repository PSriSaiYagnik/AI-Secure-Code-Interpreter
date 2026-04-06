import dspy

from utils.llm_config import build_dspy_lm


class TestCaseGenerator(dspy.Signature):

    """Generate Python tests for the submitted code.

    Write several top-level functions named test_<short_description>. Prefer only assert lines inside each
    function (plus optional docstring). Group related asserts in the same test_* function by theme.
    Do not call test_* at module level. No imports.

    Wildcard / glob matching tasks: * matches ANY contiguous substring (possibly empty), including spanning
    letters in the middle of the text. Examples that MUST be True if the API is is_match(pattern, text):
    is_match("he*o", "hallo"), is_match("he*o", "hello"), is_match("*", "x"). Never assert these as False.
    ? matches exactly one character. Re-read the user's examples before choosing expected booleans.

    The `code` input is always runnable Python (what the sandbox executes). Write tests only against it,
    not against any other language the user may have mentioned.
    """

    task: str = dspy.InputField()
    code: str = dspy.InputField()

    test_cases: str = dspy.OutputField(
        desc="Runnable Python code containing test_* functions resolving the task."
    )


class TestCaseModule:
    def __init__(self):
        self.generator = dspy.Predict(TestCaseGenerator)

    def generate(self, task, code):
        result = self.generator(
            task=task,
            code=code,
            lm=build_dspy_lm(),
        )
        return str(result.test_cases or "").strip()
