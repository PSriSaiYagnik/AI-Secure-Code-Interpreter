import builtins

MAX_RLM_ITERATIONS = 5

POLICY_ID = "secure-python-default"
POLICY_VERSION = "1.2.0"

# Top-level names denied by static import analysis (import x / from x import …).
DENIED_TOP_LEVEL_MODULES = frozenset(
    {
        "os",
        "sys",
        "subprocess",
        "socket",
        "ctypes",
        "importlib",
        "pathlib",
        "shutil",
        "pickle",
        "multiprocessing",
    }
)

_ALLOWED_BUILTIN_NAMES = (
    "__build_class__",
    "print",
    "len",
    "abs",
    "all",
    "any",
    "bin",
    "chr",
    "divmod",
    "enumerate",
    "filter",
    "format",
    "hash",
    "hex",
    "iter",
    "map",
    "max",
    "min",
    "next",
    "oct",
    "ord",
    "pow",
    "range",
    "repr",
    "reversed",
    "round",
    "slice",
    "sorted",
    "sum",
    "zip",
    "bool",
    "bytearray",
    "bytes",
    "complex",
    "dict",
    "float",
    "frozenset",
    "int",
    "list",
    "set",
    "str",
    "tuple",
    "type",
    "object",
    "staticmethod",
    "classmethod",
    "property",
    "super",
    "isinstance",
    "issubclass",
    "NotImplementedError",
    "Exception",
    "BaseException",
    "AssertionError",
    "ValueError",
    "TypeError",
    "RuntimeError",
    "KeyError",
    "IndexError",
    "AttributeError",
    "StopIteration",
    "ArithmeticError",
    "ZeroDivisionError",
)

ALLOWED_BUILTINS = {
    name: getattr(builtins, name)
    for name in _ALLOWED_BUILTIN_NAMES
    if hasattr(builtins, name)
}

# Substring checks for APIs that are easy to miss with import walks alone.
BLOCKED_PATTERNS = [
    "subprocess",
    "open(",
    "__import__",
    "input(",
]
