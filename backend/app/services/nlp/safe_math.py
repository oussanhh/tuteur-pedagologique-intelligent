"""Parse elementary math syntax without Python eval or SymPy's sympify eval path."""
from __future__ import annotations

import ast
import operator


def parse_safe_expression(source: str):
    """Build a SymPy value from a strict arithmetic-only Python expression."""
    import sympy

    source = source.strip()
    if len(source) > 500:
        raise ValueError("Expression is too long")
    tree = ast.parse(source, mode="eval")
    if sum(1 for _ in ast.walk(tree)) > 80:
        raise ValueError("Expression is too complex")

    symbols = {name: sympy.Symbol(name) for name in ("x", "y", "z", "t", "n")}
    symbols.update({"pi": sympy.pi, "E": sympy.E})
    binary_ops = {
        ast.Add: operator.add,
        ast.Sub: operator.sub,
        ast.Mult: operator.mul,
        ast.Div: operator.truediv,
        ast.Pow: operator.pow,
    }
    unary_ops = {ast.UAdd: operator.pos, ast.USub: operator.neg}

    def build(node):
        if isinstance(node, ast.Constant) and type(node.value) in (int, float):
            return sympy.Rational(str(node.value))
        if isinstance(node, ast.Name) and node.id in symbols:
            return symbols[node.id]
        if isinstance(node, ast.BinOp) and type(node.op) in binary_ops:
            return binary_ops[type(node.op)](build(node.left), build(node.right))
        if isinstance(node, ast.UnaryOp) and type(node.op) in unary_ops:
            return unary_ops[type(node.op)](build(node.operand))
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
            args = [build(argument) for argument in node.args]
            if node.keywords:
                raise ValueError("Keyword arguments are not supported")
            if node.func.id == "Eq" and len(args) == 2:
                return sympy.Eq(*args, evaluate=False)
            if node.func.id == "Rational" and len(args) == 2:
                return sympy.Rational(*args)
            if node.func.id == "sqrt" and len(args) == 1:
                return sympy.sqrt(args[0])
        raise ValueError("Expression contains unsupported syntax")

    return build(tree.body)


def compare_math_answers(student_answer: str, expected_answer: str) -> bool:
    """Compare two mathematical or textual answers safely using normalization and SymPy."""
    if not student_answer or not expected_answer:
        return False

    def _norm(s: str) -> str:
        s = s.strip().lower().replace("$", "").replace(" ", "")
        # Extract right-hand side if written like "x = 5" vs "5"
        if "=" in s:
            s = s.split("=")[-1]
        return s.replace(",", ".").replace("^", "**")

    s_norm = _norm(student_answer)
    e_norm = _norm(expected_answer)
    if s_norm == e_norm:
        return True

    try:
        import sympy
        expr_s = parse_safe_expression(s_norm)
        expr_e = parse_safe_expression(e_norm)
        return sympy.simplify(expr_s - expr_e) == 0
    except Exception:
        return False
