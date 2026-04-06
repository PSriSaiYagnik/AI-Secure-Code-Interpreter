from config import ALLOWED_BUILTINS, MAX_RLM_ITERATIONS
from sandbox.sandbox_runner import run_code, run_generated_tests
from dspy_modules.code_generator import CodeGeneratorModule
from dspy_modules.testcase_generator import TestCaseModule


class RLMEngine:
    def __init__(self):

        self.code_generator = CodeGeneratorModule()
        self.test_generator = TestCaseModule()

    def execute(self, task, metadata, status_logger=None):
        def log(msg):
            if status_logger:
                status_logger(msg)
                
        feedback = ""
        gen: dict[str, str] = {}

        for _i in range(MAX_RLM_ITERATIONS):
            log(f"**Iteration {_i + 1}:** Generating Python code...")
            gen = self.code_generator.generate(task, metadata, feedback)
            code = gen["python_code"]
            
            log(f"**Iteration {_i + 1}:** Validating and executing code...")
            result = run_code(code)
            if result["success"]:
                log(f"**Iteration {_i + 1}:** Execution successful.")
                break
                
            log(f"**Iteration {_i + 1}:** Execution failed, capturing feedback...")
            feedback = f"Error: {result['error']}"

        log("**Phase 2:** Generating unit tests...")
        tests = self.test_generator.generate(task, code)

        if result["success"]:
            log("**Phase 2:** Running generated tests in sandbox...")
            test_execution = run_generated_tests(code, tests)
            log("Test execution completed.")
        else:
            log("Skipping tests because main code failed execution.")
            test_execution = {
                "success": False,
                "output": "",
                "error": "Skipped: main code did not run successfully.",
                "case_results": [],
                "run_details": {
                    "execution_model": "Tests are not run when the main snippet fails validation or exec.",
                    "allowed_builtins": sorted(ALLOWED_BUILTINS.keys()),
                    "injected_globals": {"__name__": "__main__", "__doc__": None},
                    "steps": [
                        {
                            "name": "Run generated tests",
                            "ok": False,
                            "info": "Skipped because main code execution failed.",
                        },
                    ],
                },
            }

        return {
            "code": code,
            "execution_notice": gen.get("execution_notice", ""),
            "reference_code_not_executed": gen.get("reference_code_not_executed", ""),
            "reference_language": gen.get("reference_language", ""),
            "execution": result,
            "tests": tests,
            "test_execution": test_execution,
        }
