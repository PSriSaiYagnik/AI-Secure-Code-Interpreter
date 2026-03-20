from config import DENIED_TOP_LEVEL_MODULES, POLICY_ID, POLICY_VERSION


def generate_metadata():
    metadata = {
        "language": "Python",
        "version": "3.11",
        "environment": "sandbox",
        "execution_runtime": "python_only_in_process",
        "policy": {"id": POLICY_ID, "version": POLICY_VERSION},
        "allowed_libraries": ["math", "random"],
        "restricted_modules": sorted(DENIED_TOP_LEVEL_MODULES),
        "execution_limits": {"max_time": "5 seconds"},
    }
    return metadata
