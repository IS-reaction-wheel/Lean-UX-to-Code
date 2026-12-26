"""クリーンアーキテクチャの層間依存ルールを AST 解析で自動検証するテスト."""

from __future__ import annotations

import ast
from pathlib import Path

SRC_ROOT = Path(__file__).resolve().parent.parent / "src"


def _collect_imports(py_file: Path) -> set[str]:
    """Python ファイル内の全 import モジュール名を抽出する."""
    tree = ast.parse(py_file.read_text(encoding="utf-8"))
    imported: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                imported.add(alias.name)
        elif isinstance(node, ast.ImportFrom) and node.module:
            imported.add(node.module)
    return imported


def _assert_no_forbidden_imports(subdir: str, forbidden_prefixes: tuple[str, ...]) -> None:
    """指定ディレクトリ配下に禁止プレフィックスの import が存在しないことを検証する."""
    target_dir = SRC_ROOT / subdir
    violations: list[str] = []
    for py_file in sorted(target_dir.rglob("*.py")):
        for mod in _collect_imports(py_file):
            if any(mod == prefix or mod.startswith(prefix + ".") for prefix in forbidden_prefixes):
                violations.append(f"{py_file.relative_to(SRC_ROOT)} -> {mod}")
    assert violations == [], f"依存方向違反を検知しました: {violations}"


def test_domain_layer_has_no_external_or_outer_dependencies() -> None:
    """Domain 層は標準ライブラリのみに依存し、外部ライブラリ・外側層へ依存しない."""
    _assert_no_forbidden_imports(
        "domain",
        (
            "nicegui",
            "pandas",
            "src.application",
            "src.infrastructure",
            "src.presentation",
            "notebook",
        ),
    )


def test_application_layer_does_not_depend_on_outer_layers() -> None:
    """Application 層は NiceGUI・pandas・Infrastructure・Presentation へ依存しない."""
    _assert_no_forbidden_imports(
        "application",
        ("nicegui", "pandas", "src.infrastructure", "src.presentation", "notebook"),
    )


def test_infrastructure_layer_does_not_depend_on_ui() -> None:
    """Infrastructure 層は NiceGUI・Presentation へ依存しない."""
    _assert_no_forbidden_imports(
        "infrastructure",
        ("nicegui", "src.presentation", "notebook"),
    )


def test_presentation_layer_is_decoupled_from_pandas_and_infrastructure() -> None:
    """Presentation 層は pandas および Infrastructure 実装へ直接依存しない."""
    _assert_no_forbidden_imports(
        "presentation",
        ("pandas", "src.infrastructure", "notebook"),
    )


def test_presenters_are_pure_and_independent_of_nicegui() -> None:
    """Presentation 層の presenters/ は NiceGUI に依存しない純粋関数群である."""
    _assert_no_forbidden_imports(
        "presentation/presenters",
        ("nicegui", "pandas", "src.infrastructure", "notebook"),
    )
