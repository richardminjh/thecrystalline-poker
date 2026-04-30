"""Build a single-file Fullhouse submission from the bot2 package.

The engine submission portal expects one `bot.py`. During development we keep
bot2 split into normal modules for testability, then embed those module sources
into a generated loader. The generated file performs no runtime file I/O.
"""
from __future__ import annotations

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


def build() -> str:
    sources = {}
    for module in MODULE_ORDER:
        path = _module_path(module)
        sources[module] = path.read_text(encoding="utf-8")

    out = [
        '"""Generated Fullhouse submission file. Do not edit by hand."""',
        "from __future__ import annotations",
        "",
        "import sys",
        "import types",
        "",
        f"_SOURCES = {sources!r}",
        "",
        "_PACKAGES = {'bot2', 'bot2.util', 'bot2.opponent'}",
        "",
        "def _install_module(name: str, source: str) -> None:",
        "    mod = types.ModuleType(name)",
        "    mod.__file__ = f'<embedded {name}>'",
        "    mod.__package__ = name if name in _PACKAGES else name.rpartition('.')[0]",
        "    if name in _PACKAGES:",
        "        mod.__path__ = []",
        "    sys.modules[name] = mod",
        "    exec(compile(source, mod.__file__, 'exec'), mod.__dict__)",
        "",
        "for _name, _source in _SOURCES.items():",
        "    _install_module(_name, _source)",
        "",
        "from bot2.decide import decide, reset_match_state, BOT_NAME, BOT_AVATAR  # noqa: E402,F401",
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
