import ast
import contextlib
import io

from config import ALLOWED_BUILTINS, DENIED_TOP_LEVEL_MODULES
from sandbox.validator import validate_code


def _top_level_module(name: str | None) -> str | None:
    if not name:
        return None
    return name.split(".", 1)[0]


def _exc_message(exc: BaseException) -> str:
    """AssertionError and others can have an empty str(); avoid blank UI messages."""
    msg = str(exc).strip()
    if msg:
        return msg
    return f"{type(exc).__name__} (no message — usually a failing assert)"


def _sandbox_failure_message(exc: BaseException) -> str:
    if isinstance(exc, ImportError):
        mod_name = getattr(exc, "name", None)
        if isinstance(mod_name, str) and mod_name:
            tl = _top_level_module(mod_name)
            blocked = mod_name in DENIED_TOP_LEVEL_MODULES or (
                tl is not None and tl in DENIED_TOP_LEVEL_MODULES
            )
            if blocked:
                label = tl or mod_name
                return (
                    "Execution failed in sandbox\n\n"
                    "Reason: runtime policy violation — attempted import of blocked module "
                    f"'{label}'\n"
                    "Exit code: 1"
                )
    return (
        "Execution failed in sandbox\n\n"
        f"Reason: {_exc_message(exc)}\n"
        "Exit code: 1"
    )


def _base_run_details() -> dict:
    allowed_names = sorted(ALLOWED_BUILTINS.keys())
    return {
        "execution_model": (
            "Code runs inside the Streamlit server process using Python's built-in "
            "`exec()` with a custom global namespace—not a separate container or VM."
        ),
        "allowed_builtins": allowed_names,
        "injected_globals": {"__name__": "__main__", "__doc__": None},
        "steps": [],
    }


def _exec_globals() -> dict:
    return {
        "__builtins__": ALLOWED_BUILTINS,
        "__name__": "__main__",
        "__doc__": None,
    }


def run_code(code: str) -> dict:
    run_details = _base_run_details()

    try:
        validate_code(code)
    except ValueError as e:
        run_details["steps"] = [
            {"name": "Static safety check", "ok": False, "info": str(e)},
        ]
        return {
            "success": False,
            "output": "",
            "error": str(e),
            "run_details": run_details,
        }

    run_details["steps"].append(
        {
            "name": "Static safety check",
            "ok": True,
            "info": "AST import policy and blocked-pattern checks passed.",
        }
    )

    allowed_globals = _exec_globals()
    stdout = io.StringIO()
    allowed_names = run_details["allowed_builtins"]

    try:
        with contextlib.redirect_stdout(stdout):
            exec(code, allowed_globals)
        run_details["steps"].append(
            {
                "name": "Restricted exec()",
                "ok": True,
                "info": (
                    f"Executed with {len(allowed_names)} allowlisted builtins; "
                    "stdout was captured below."
                ),
            }
        )
        return {
            "success": True,
            "output": stdout.getvalue(),
            "error": None,
            "run_details": run_details,
        }
    except Exception as e:
        run_details["steps"].append(
            {"name": "Restricted exec()", "ok": False, "info": _exc_message(e)},
        )
        return {
            "success": False,
            "output": stdout.getvalue(),
            "error": _sandbox_failure_message(e),
            "run_details": run_details,
        }


def _strip_test_runner_calls(tree: ast.Module) -> list:
    new_body = []
    for node in tree.body:
        if isinstance(node, ast.Expr) and isinstance(node.value, ast.Call):
            fn = node.value.func
            if isinstance(fn, ast.Name) and fn.id.startswith("test_"):
                continue
        new_body.append(node)
    return new_body


def _ordered_test_function_names(body: list) -> list[str]:
    return [
        n.name
        for n in body
        if isinstance(n, ast.FunctionDef) and n.name.startswith("test_")
    ]


def _assert_checked_summary(node: ast.Assert) -> str:
    """Short label for what is being exercised (e.g. call + inputs for assert fib(10) == ...)."""
    if not hasattr(ast, "unparse"):
        return ""
    t = node.test
    if isinstance(t, ast.Compare) and isinstance(t.left, ast.Call):
        return ast.unparse(t.left)
    text = ast.unparse(t).replace("\n", " ").strip()
    if len(text) > 180:
        return text[:177] + "..."
    return text


def _is_assert_only_test_function(node: ast.FunctionDef) -> bool:
    """True if the body is only docstring / pass / assert (run asserts one-by-one for clearer failures)."""
    has_assert = False
    for stmt in node.body:
        if isinstance(stmt, ast.Assert):
            has_assert = True
            continue
        if isinstance(stmt, ast.Pass):
            continue
        if isinstance(stmt, ast.Expr):
            v = stmt.value
            if isinstance(v, ast.Constant) and isinstance(v.value, str):
                continue
        return False
    return has_assert


def _run_single_asserts(func_node: ast.FunctionDef, g: dict, stdout: io.StringIO) -> list[dict]:
    results = []
    check_idx = 0
    for stmt in func_node.body:
        if isinstance(stmt, ast.Assert):
            check_idx += 1
            label = f"{func_node.name} · check {check_idx}"
            snippet = ast.unparse(stmt) if hasattr(ast, "unparse") else "assert ..."
            checked = _assert_checked_summary(stmt)
            try:
                with contextlib.redirect_stdout(stdout):
                    mod = ast.Module(body=[stmt], type_ignores=[])
                    exec(compile(mod, f"<{func_node.name}_check{check_idx}>", "exec"), g)
                results.append(
                    {
                        "name": label,
                        "ok": True,
                        "error": None,
                        "source": snippet,
                        "checked": checked,
                    },
                )
            except Exception as e:
                results.append(
                    {
                        "name": label,
                        "ok": False,
                        "error": _exc_message(e),
                        "source": snippet,
                        "checked": checked,
                    },
                )
    return results


def run_generated_tests(main_code: str, test_code: str) -> dict:
    run_details = _base_run_details()
    run_details["execution_model"] = (
        "Tests run in the same restricted namespace after the main snippet. "
        "If each test_* function contains only assert statements, every assert is run separately "
        "so failures point to the exact line; otherwise the whole function is one case."
    )

    def fail_return(msg: str, step_name: str) -> dict:
        run_details["steps"].append({"name": step_name, "ok": False, "info": msg})
        return {
            "success": False,
            "output": "",
            "error": msg,
            "run_details": run_details,
            "case_results": [],
        }

    try:
        validate_code(main_code)
    except ValueError as e:
        return fail_return(str(e), "Validate main code")
    run_details["steps"].append(
        {
            "name": "Validate main code",
            "ok": True,
            "info": "AST import policy and blocked-pattern checks passed for main code.",
        },
    )

    try:
        validate_code(test_code)
    except ValueError as e:
        return fail_return(str(e), "Validate test code")
    run_details["steps"].append(
        {
            "name": "Validate test code",
            "ok": True,
            "info": "AST import policy and blocked-pattern checks passed for tests.",
        },
    )

    allowed_globals = _exec_globals()
    stdout = io.StringIO()

    try:
        with contextlib.redirect_stdout(stdout):
            exec(main_code, allowed_globals)
        run_details["steps"].append(
            {
                "name": "exec() main code",
                "ok": True,
                "info": "Main definitions loaded into the sandbox namespace.",
            },
        )
    except Exception as e:
        run_details["steps"].append(
            {"name": "exec() main code", "ok": False, "info": _exc_message(e)},
        )
        return {
            "success": False,
            "output": stdout.getvalue(),
            "error": _sandbox_failure_message(e),
            "run_details": run_details,
            "case_results": [],
        }

    try:
        tree = ast.parse(test_code)
    except SyntaxError as e:
        return fail_return(str(e), "Parse test code")

    body = _strip_test_runner_calls(tree)
    test_names = _ordered_test_function_names(body)
    case_results: list[dict] = []

    if body:
        try:
            setup_mod = ast.Module(body=body, type_ignores=[])
            with contextlib.redirect_stdout(stdout):
                exec(compile(setup_mod, "<tests_setup>", "exec"), allowed_globals)
        except Exception as e:
            run_details["steps"].append(
                {"name": "Load test definitions", "ok": False, "info": _exc_message(e)},
            )
            return {
                "success": False,
                "output": stdout.getvalue(),
                "error": _sandbox_failure_message(e),
                "run_details": run_details,
                "case_results": [],
            }
        run_details["steps"].append(
            {
                "name": "Load test definitions",
                "ok": True,
                "info": "Test functions registered (top-level test_*() calls skipped).",
            },
        )

    if test_names:
        for name in test_names:
            node = next(n for n in body if isinstance(n, ast.FunctionDef) and n.name == name)
            if _is_assert_only_test_function(node):
                case_results.extend(_run_single_asserts(node, allowed_globals, stdout))
                continue
            if name not in allowed_globals or not callable(allowed_globals[name]):
                case_results.append(
                    {
                        "name": name,
                        "ok": False,
                        "error": "Not a callable in namespace",
                        "source": "",
                        "checked": "",
                    },
                )
                continue
            try:
                with contextlib.redirect_stdout(stdout):
                    allowed_globals[name]()
                case_results.append(
                    {
                        "name": name,
                        "ok": True,
                        "error": None,
                        "source": f"def {name}(...):",
                        "checked": f"`{name}()` (whole function)",
                    },
                )
            except Exception as e:
                case_results.append(
                    {
                        "name": name,
                        "ok": False,
                        "error": _exc_message(e),
                        "source": f"def {name}(...):",
                        "checked": f"`{name}()` (whole function)",
                    },
                )
    elif body:
        case_results.append(
            {
                "name": "Test module (no `test_*` functions — helpers only)",
                "ok": True,
                "error": None,
                "source": "",
                "checked": "Definitions loaded only",
            },
        )
    else:
        try:
            with contextlib.redirect_stdout(stdout):
                exec(test_code, allowed_globals)
            case_results.append(
                {
                    "name": "Full test script (fallback)",
                    "ok": True,
                    "error": None,
                    "source": "",
                    "checked": "Entire test script (exec)",
                },
            )
        except Exception as e:
            case_results.append(
                {
                    "name": "Full test script (fallback)",
                    "ok": False,
                    "error": _exc_message(e),
                    "source": "",
                    "checked": "Entire test script (exec)",
                },
            )

    passed = sum(1 for c in case_results if c["ok"])
    total = len(case_results)
    all_ok = total > 0 and passed == total

    run_details["steps"].append(
        {
            "name": "Run test cases",
            "ok": all_ok,
            "info": f"Ran {total} case(s): {passed} passed, {total - passed} failed.",
        },
    )

    first_fail = next((c for c in case_results if not c["ok"]), None)
    summary_error = None
    if not all_ok:
        summary_error = (first_fail.get("error") if first_fail else None) or "One or more tests failed (see case table)."

    return {
        "success": all_ok,
        "output": stdout.getvalue(),
        "error": None if all_ok else summary_error,
        "run_details": run_details,
        "case_results": case_results,
    }
