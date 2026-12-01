"""Expression trees for a transcription version (layer L3: interpretation, never a rewrite).

Each line's checkable form is split at its relation (=, <, >, <=, >=) and every side is turned into a tree
exactly as written: nothing is simplified, expanded, reordered or evaluated, so `3x = 14` stays
3·x = 14 and `2 + 3` stays an addition. Parsing goes through the verifier's own safety checks and tokeniser
(no Python evaluation of student text). A line that cannot be parsed keeps status "failed" or "prose" with
its text untouched; nothing is forced into an equation.
"""

from __future__ import annotations

import ast
import re

PARSER_VERSION = "tx-structure-1"
_RELATIONS = re.compile(r"(<=|>=|≤|≥|=|<|>)")
_OPS = {ast.Add: "+", ast.Sub: "-", ast.Mult: "*", ast.Div: "/", ast.Pow: "^"}


def structure(checkable: str | None) -> dict:
    if not checkable or not checkable.strip():
        return {"status": "prose"}
    try:
        from engine.pipeline.notation import normalise
        text = normalise(checkable)
    except Exception:            # the notation layer refuses some inputs; keep the line unparsed
        return {"status": "failed", "reason": "notation"}
    parts = _RELATIONS.split(text)
    sides, relations = parts[0::2], parts[1::2]
    if any(not s.strip() for s in sides):
        return {"status": "failed", "reason": "incomplete relation"}
    trees = []
    for side in sides:
        tree = _tree(side.strip())
        if tree is None:
            return {"status": "failed", "reason": "not plain mathematics"}
        trees.append(tree)
    if not relations:
        return {"status": "ok", "kind": "expression", "expr": trees[0]}
    return {"status": "ok", "kind": "relation",
            "relations": [r.replace("≤", "<=").replace("≥", ">=") for r in relations], "sides": trees}


def _tree(text: str) -> dict | None:
    from engine.pipeline.verifier import UnsafeExpressionError, _safe_tokens, safe_parse
    try:
        safe_parse(text)                       # the verifier's whitelist: refuse anything it would refuse
        tokens, _ = _safe_tokens(text)
        expr = " ".join("**" if t == "^" else t for t in tokens)
        return _node(ast.parse(expr, mode="eval").body)
    except (UnsafeExpressionError, SyntaxError, ValueError, TypeError, RecursionError):
        return None


def _node(n: ast.AST) -> dict:
    if isinstance(n, ast.BinOp) and type(n.op) in _OPS:
        return {"op": _OPS[type(n.op)], "args": [_node(n.left), _node(n.right)]}
    if isinstance(n, ast.UnaryOp) and isinstance(n.op, (ast.USub, ast.UAdd)):
        return {"op": "neg" if isinstance(n.op, ast.USub) else "pos", "args": [_node(n.operand)]}
    if isinstance(n, ast.Constant) and isinstance(n.value, (int, float)):
        return {"num": repr(n.value)}
    if isinstance(n, ast.Name):
        return {"sym": n.id}
    if isinstance(n, ast.Call) and isinstance(n.func, ast.Name):
        return {"fn": n.func.id, "args": [_node(a) for a in n.args]}
    raise ValueError(f"unsupported node {type(n).__name__}")


def structures(lines: list[dict]) -> list[dict]:
    return [{"key": line["key"], **structure(line.get("checkable"))} for line in lines]
