"""Repository convention checks."""

import ast
from pathlib import Path

_TESTS_DIR = Path(__file__).resolve().parent
_APPLICATION_PACKAGE = "arma3_query_modpack"
_ALLOWED_APPLICATION_SEAM = ("arma3_query_modpack.cli", "main")


def _application_import_violations(path: Path) -> list[str]:
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    allowed_module, allowed_name = _ALLOWED_APPLICATION_SEAM
    violations: list[str] = []

    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            violations.extend(
                f"{path}:{node.lineno} imports {alias.name}"
                for alias in node.names
                if alias.name == _APPLICATION_PACKAGE
                or alias.name.startswith(f"{_APPLICATION_PACKAGE}.")
            )
        elif isinstance(node, ast.ImportFrom):
            module = node.module or ""

            if module != _APPLICATION_PACKAGE and not module.startswith(
                f"{_APPLICATION_PACKAGE}.",
            ):
                continue

            violations.extend(
                f"{path}:{node.lineno} imports {module}.{alias.name}"
                for alias in node.names
                if (module, alias.name) != (allowed_module, allowed_name)
            )

    return violations


def test_tests_only_import_application_code_through_cli_main() -> None:
    """Application code under test is reached only through cli.main."""
    violations = [
        violation
        for path in sorted(_TESTS_DIR.rglob("*.py"))
        for violation in _application_import_violations(path)
    ]
    assert not violations, "\n".join(violations)
