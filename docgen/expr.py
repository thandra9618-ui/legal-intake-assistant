"""A small, safe expression language for question logic (show_if, include_if, validations, computed fields).

Grammar (same as web/logic.js): or / and / not, comparisons (== != < <= > >= in), string / number / bool literals,
lists, dict literals with [key] lookup, and `a if cond else b`. Anything else (calls, attributes, imports) is rejected.
"""
import ast

ALLOWED = (ast.Expression, ast.BoolOp, ast.And, ast.Or, ast.UnaryOp, ast.Not, ast.Compare, ast.Eq, ast.NotEq, ast.Lt,
           ast.LtE, ast.Gt, ast.GtE, ast.In, ast.NotIn, ast.Name, ast.Load, ast.Constant, ast.List, ast.Tuple, ast.Dict,
           ast.Subscript, ast.IfExp)


class ExprError(ValueError):
    pass


def check(src: str) -> ast.Expression:
    try:
        tree = ast.parse(src, mode="eval")
    except SyntaxError as e:
        raise ExprError(f"syntax error in '{src}': {e.msg}") from e
    for node in ast.walk(tree):
        if not isinstance(node, ALLOWED):
            raise ExprError(f"'{type(node).__name__}' is not allowed in '{src}'")
    return tree


def names(src: str) -> set[str]:
    return {n.id for n in ast.walk(check(src)) if isinstance(n, ast.Name) and n.id not in ("True", "False", "None")}


def evaluate(src: str, env: dict):
    tree = check(src)

    def ev(n):
        if isinstance(n, ast.Expression):
            return ev(n.body)
        if isinstance(n, ast.Constant):
            return n.value
        if isinstance(n, ast.Name):
            if n.id in ("true", "True"):
                return True
            if n.id in ("false", "False"):
                return False
            return env.get(n.id)          # unanswered / hidden questions are None
        if isinstance(n, (ast.List, ast.Tuple)):
            return [ev(e) for e in n.elts]
        if isinstance(n, ast.Dict):
            return {ev(k): ev(v) for k, v in zip(n.keys, n.values)}
        if isinstance(n, ast.Subscript):
            return ev(n.value).get(ev(n.slice))
        if isinstance(n, ast.IfExp):
            return ev(n.body) if ev(n.test) else ev(n.orelse)
        if isinstance(n, ast.UnaryOp):
            return not ev(n.operand)
        if isinstance(n, ast.BoolOp):
            if isinstance(n.op, ast.And):
                return all(ev(v) for v in n.values)
            return any(ev(v) for v in n.values)
        if isinstance(n, ast.Compare):
            left = ev(n.left)
            for op, c in zip(n.ops, n.comparators):
                right = ev(c)
                try:
                    ok = {ast.Eq: lambda a, b: a == b, ast.NotEq: lambda a, b: a != b, ast.Lt: lambda a, b: a < b,
                          ast.LtE: lambda a, b: a <= b, ast.Gt: lambda a, b: a > b, ast.GtE: lambda a, b: a >= b,
                          ast.In: lambda a, b: a in b, ast.NotIn: lambda a, b: a not in b}[type(op)](left, right)
                except TypeError:
                    ok = False             # comparing with an unanswered value is simply false
                if not ok:
                    return False
                left = right
            return True
        raise ExprError(type(n).__name__)

    return ev(tree)
