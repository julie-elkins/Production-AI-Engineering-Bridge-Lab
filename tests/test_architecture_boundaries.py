"""Architecture invariants that keep the orchestrator on the tool boundary.

This file checks an absence property: orchestrator code must not import the policy
implementation directly. The test uses Python's standard import parser rather than
executing the application, because the invariant is about dependency shape and must
remain testable without AWS calls or model requests.
"""

import ast
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[1]
ORCHESTRATOR_DIR = REPO_ROOT / "orchestrator"
FORBIDDEN_MODULE = "agent_tools.policy"


def _direct_policy_imports(source: str, filename: str) -> list[str]:
    """Return formatted violations for direct policy imports in one source file."""
    tree = ast.parse(source, filename=filename)
    violations: list[str] = []

    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            imported_modules = (alias.name for alias in node.names)
            if any(
                module == FORBIDDEN_MODULE or module.startswith(f"{FORBIDDEN_MODULE}.")
                for module in imported_modules
            ):
                violations.append(f"{filename}:{node.lineno}: direct {FORBIDDEN_MODULE} import")

        if isinstance(node, ast.ImportFrom):
            module = node.module or ""
            imports_policy_name = module == "agent_tools" and any(
                alias.name == "policy" for alias in node.names
            )
            imports_from_policy = module == FORBIDDEN_MODULE or module.startswith(
                f"{FORBIDDEN_MODULE}."
            )
            if imports_policy_name or imports_from_policy:
                violations.append(f"{filename}:{node.lineno}: direct {FORBIDDEN_MODULE} import")

    return violations


def test_orchestrator_does_not_import_policy_directly() -> None:
    """Keep policy behind the registry, where shared tool controls are declared."""
    violations = [
        violation
        for path in sorted(ORCHESTRATOR_DIR.glob("*.py"))
        for violation in _direct_policy_imports(path.read_text(), str(path.relative_to(REPO_ROOT)))
    ]

    assert not violations, "\n".join(violations)


def test_direct_policy_import_forms_are_detected() -> None:
    """Prove the absence check fails if a forbidden import is introduced."""
    forbidden_sources = (
        "import agent_tools.policy",
        "import agent_tools.policy as policy",
        "from agent_tools import policy",
        "from agent_tools import policy as policy",
        "from agent_tools.policy import search_policy",
    )

    for source in forbidden_sources:
        assert _direct_policy_imports(source, "mutant.py") == [
            "mutant.py:1: direct agent_tools.policy import"
        ]


def test_registry_and_contract_imports_remain_allowed() -> None:
    """Keep the approved registry and contract imports available to orchestration."""
    source = "from agent_tools import contracts\nfrom agent_tools.registry import BY_NAME\n"

    assert _direct_policy_imports(source, "allowed.py") == []
