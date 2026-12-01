"""AST scan of every HTTPException/ApiError raise site in src/ (shared by the error-code tests)."""
import ast
from pathlib import Path

from prepzy_check import errors

SRC = Path(__file__).resolve().parents[1] / "src"


def _detail(node: ast.AST | None) -> str | None:
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return node.value
    if isinstance(node, ast.JoinedStr):
        return "".join(v.value if isinstance(v, ast.Constant) else "x" for v in node.values)
    return None                       # dynamic (str(exc), a variable): classified by status alone


def raise_sites() -> list[dict]:
    """Every HTTPException(...) / ApiError(...) construction under src/, with the code it gets."""
    out = []
    for path in sorted(SRC.rglob("*.py")):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if not isinstance(node, ast.Call):
                continue
            name = getattr(node.func, "id", getattr(node.func, "attr", ""))
            if name not in ("HTTPException", "ApiError"):
                continue
            kw = {k.arg: k.value for k in node.keywords}
            args = list(node.args)
            status_node = kw.get("status_code") or (args[0] if args else None)
            if not (isinstance(status_node, ast.Constant) and isinstance(status_node.value, int)):
                out.append({"file": path.name, "line": node.lineno, "status": None, "code": None})
                continue
            status = status_node.value
            if name == "ApiError":
                code_node = kw.get("code") or (args[1] if len(args) > 1 else None)
                code = code_node.value if isinstance(code_node, ast.Constant) else None
                det = _detail(kw.get("detail") or (args[2] if len(args) > 2 else None))
            else:
                det = _detail(kw.get("detail") or (args[1] if len(args) > 1 else None))
                code = errors.classify(status, det)
            out.append({"file": path.name, "line": node.lineno, "status": status, "code": code,
                        "detail": det})
    return out
