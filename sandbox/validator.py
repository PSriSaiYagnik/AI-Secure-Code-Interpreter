import ast

from config import BLOCKED_PATTERNS, DENIED_TOP_LEVEL_MODULES, POLICY_ID, POLICY_VERSION

POLICY_LABEL = f"{POLICY_ID} v{POLICY_VERSION}"


def _top_level(module_name: str | None) -> str | None:
    if not module_name:
        return None
    return module_name.split(".", 1)[0]


def _preflight_block(
    *,
    reason: str,
    line_no: int,
    line_text: str,
    hint: str,
) -> None:
    raise ValueError(
        "Code blocked before execution\n\n"
        f"Reason: {reason}\n"
        f"  Line {line_no}: {line_text}\n"
        f"Policy: {POLICY_LABEL}\n"
        f"Hint: {hint}"
    )


def _first_line_matching(source: str, needle: str) -> tuple[int, str] | None:
    for i, line in enumerate(source.splitlines(), start=1):
        if needle in line:
            return i, line.strip()
    return None


def _import_violations(tree: ast.AST, source: str) -> list[tuple[int, str, str]]:
    """Return (lineno, one_line_snippet, kind) for denied imports."""
    out: list[tuple[int, str, str]] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                tl = _top_level(alias.name)
                if tl in DENIED_TOP_LEVEL_MODULES:
                    snippet = (
                        ast.get_source_segment(source, node)
                        or f"import {alias.name}"
                    ).strip()
                    first = snippet.split("\n", 1)[0].strip()
                    out.append((node.lineno, first, "disallowed import"))
        elif isinstance(node, ast.ImportFrom):
            if node.level and node.level > 0:
                continue
            tl = _top_level(node.module)
            if tl in DENIED_TOP_LEVEL_MODULES:
                snippet = (
                    ast.get_source_segment(source, node)
                    or f"from {node.module} import …"
                ).strip()
                first = snippet.split("\n", 1)[0].strip()
                out.append((node.lineno, first, "disallowed import"))
    out.sort(key=lambda x: (x[0], x[1]))
    return out


def _hint_for_pattern(pattern: str) -> str:
    if pattern == "subprocess":
        return "Do not spawn processes or shells. Use pure-Python or allowed libraries only."
    if pattern == "open(":
        return "File and stream I/O is not allowed in this sandbox. Keep logic in-memory only."
    if pattern == "__import__":
        return "Dynamic imports are not allowed. Use only allowlisted static imports."
    if pattern == "input(":
        return "Interactive input() is not allowed. Hardcode your arguments or examples instead of prompting the user."
    return "Remove this construct or ask for a version that complies with the policy."


def validate_code(code: str) -> bool:
    try:
        tree = ast.parse(code)
    except SyntaxError as e:
        line_no = e.lineno or 1
        line_text = (e.text or e.msg or "syntax error").strip()
        _preflight_block(
            reason="invalid Python syntax",
            line_no=line_no,
            line_text=line_text,
            hint="Fix syntax errors before execution.",
        )

    for lineno, snippet, _kind in _import_violations(tree, code):
        _preflight_block(
            reason="disallowed import",
            line_no=lineno,
            line_text=snippet,
            hint=(
                "Remove filesystem/OS access and other restricted modules. "
                "If you need paths or the host environment, ask for a version that uses only allowed libraries."
            ),
        )

    for pattern in BLOCKED_PATTERNS:
        if pattern not in code:
            continue
        found = _first_line_matching(code, pattern)
        if not found:
            continue
        line_no, line_text = found
        _preflight_block(
            reason="blocked pattern",
            line_no=line_no,
            line_text=line_text,
            hint=_hint_for_pattern(pattern),
        )

    return True
