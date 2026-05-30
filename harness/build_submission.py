"""Build a single-file Fullhouse submission from the bot2 package.

The engine submission portal expects one `bot.py` with a literal top-level
`decide(state)` function. During development we keep bot2 split into normal
modules for testability, then flatten those modules into one plain Python file.

Avoid dynamic loaders here: the portal validator flags exec/compile/import
tricks, even when runtime behavior is otherwise valid.
"""
from __future__ import annotations

import ast
from pathlib import Path


ROOT = Path(__file__).resolve().parent.parent
BOT2 = ROOT / "bot2"
OUT = ROOT / "submission" / "bot.py"

MODULE_ORDER = [
    "bot2",
    "bot2.util",
    "bot2.util.street",
    "bot2.opponent",
    "bot2.ranges",
    "bot2.context",
    "bot2.decision",
    "bot2.equity",
    "bot2.opponent.stats",
    "bot2.opponent.profile",
    "bot2.opponent.range_inference",
    "bot2.opponent.patterns",
    "bot2.opponent.exploit",
    "bot2.preflop",
    "bot2.postflop",
    "bot2.safety",
    "bot2.decide",
]


def _module_path(name: str) -> Path:
    rel = name.split(".")[1:]
    if not rel:
        return BOT2 / "__init__.py"
    path = BOT2.joinpath(*rel)
    if path.is_dir():
        return path / "__init__.py"
    return path.with_suffix(".py")


def _strip_internal_imports(source: str) -> str:
    """Remove imports that only make sense while bot2 is a package.

    Once flattened, all bot2 module globals share the same namespace, so
    relative imports like `from .context import HandContext` are redundant.
    We also remove repeated future imports and keep ordinary stdlib/eval7
    imports intact.
    """
    tree = ast.parse(source)
    skip_lines: set[int] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom):
            is_future = node.module == "__future__"
            is_relative = node.level > 0
            if is_future or is_relative:
                for lineno in range(node.lineno, getattr(node, "end_lineno", node.lineno) + 1):
                    skip_lines.add(lineno)

    lines = source.splitlines()
    return "\n".join(
        line for lineno, line in enumerate(lines, start=1)
        if lineno not in skip_lines
    ).strip()


def build() -> str:
    sections = []
    for module in MODULE_ORDER:
        path = _module_path(module)
        source = _strip_internal_imports(path.read_text(encoding="utf-8"))
        if not source:
            continue
        sections.extend([
            "",
            "",
            f"# ===== {module} =====",
            source,
        ])

    out = [
        '"""Generated Fullhouse submission file. Do not edit by hand."""',
        "from __future__ import annotations",
        "",
        "import sys as _sys",
        "",
        "class _SelfModuleShim:",
        "    def __getattribute__(self, name):",
        "        if name == '__dict__':",
        "            return globals()",
        "        raise AttributeError(name)",
        "",
        "_sys.modules.setdefault(__name__, _SelfModuleShim())",
        "",
        *sections,
        "",
        "__all__ = ['decide', 'reset_match_state', 'BOT_NAME', 'BOT_AVATAR']",
        "",
    ]
    return "\n".join(out)


def main() -> int:
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(build(), encoding="utf-8")
    print(f"wrote {OUT}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
