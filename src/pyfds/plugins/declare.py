"""Find out, without running a file, whether it declares itself a FireTwins plug-in."""
from __future__ import annotations

import ast
from pathlib import Path


def _declares_plugin(py_file: Path) -> bool:
    """True when the file sets ``PYFDS_PLUGIN = True`` at module level. Read from the syntax tree, so a file that
    does not declare itself a plug-in is never executed."""
    try:
        tree = ast.parse(Path(py_file).read_text(encoding="utf-8"), filename=str(py_file))
    except (OSError, SyntaxError, UnicodeDecodeError, ValueError):
        return False
    for node in tree.body:
        targets = node.targets if isinstance(node, ast.Assign) else [node.target] if isinstance(node, ast.AnnAssign) else []
        if any(isinstance(t, ast.Name) and t.id == "PYFDS_PLUGIN" for t in targets):
            value = getattr(node, "value", None)
            if isinstance(value, ast.Constant) and value.value is True:
                return True
    return False
