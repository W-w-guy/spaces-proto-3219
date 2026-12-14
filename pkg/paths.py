"""打包 / 变异 / 注入 / 日志工具共用的排除清单（单一来源）。"""
from __future__ import annotations

SKIP_DIRS = frozenset({
    "__pycache__", ".pytest_cache", ".hypothesis", ".mypy_cache",
    ".ruff_cache", ".git", "dist", "_frames",
})
KEEP_NAMES = frozenset({"__init__.py", "__main__.py"})
TEXT_EXT = (".py", ".md", ".csv", ".json", ".txt", ".yml", ".yaml", ".xml",
            ".html", ".log", ".ini", ".cfg", ".toml", ".sh", ".gitignore", ".gitattributes")


def is_private(name: str) -> bool:
    return name.startswith("_") and name not in KEEP_NAMES
