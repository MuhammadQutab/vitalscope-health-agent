"""Tool 3: Calculator - multi-step maths WITHOUT eval().

The expression is parsed into an AST and walked by hand. Only whitelisted node
types, operators, functions and constants are allowed, so no arbitrary code can run.

Multi-step calculations are supported: separate statements with ";" or newlines and
use variables, e.g.  "days_total = 31; today = 22; days_total - today".
The value of the last statement is returned.
"""

import ast
import math
import operator

from langchain_core.tools import tool

_BINARY_OPS = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.FloorDiv: operator.floordiv,
    ast.Mod: operator.mod,
    ast.Pow: operator.pow,
}
_UNARY_OPS = {ast.UAdd: operator.pos, ast.USub: operator.neg}

_FUNCTIONS = {
    "sqrt": math.sqrt,
    "abs": abs,
    "round": round,
    "min": min,
    "max": max,
    "sum": lambda *a: sum(a),
    "log": math.log,
    "log10": math.log10,
    "exp": math.exp,
    "floor": math.floor,
    "ceil": math.ceil,
    "sin": math.sin,
    "cos": math.cos,
    "tan": math.tan,
}
_CONSTANTS = {"pi": math.pi, "e": math.e}

MAX_EXPONENT = 1000
MAX_EXPR_LENGTH = 500


class CalculatorError(ValueError):
    """Raised for anything the calculator refuses to evaluate."""


def _eval(node: ast.AST, variables: dict):
    if isinstance(node, ast.Constant):
        if isinstance(node.value, bool) or not isinstance(node.value, (int, float)):
            raise CalculatorError("only numbers are allowed")
        return node.value
    if isinstance(node, ast.Name):
        if node.id in variables:
            return variables[node.id]
        if node.id in _CONSTANTS:
            return _CONSTANTS[node.id]
        raise CalculatorError(f"unknown name '{node.id}'")
    if isinstance(node, ast.BinOp) and type(node.op) in _BINARY_OPS:
        left = _eval(node.left, variables)
        right = _eval(node.right, variables)
        if isinstance(node.op, ast.Pow) and abs(right) > MAX_EXPONENT:
            raise CalculatorError(f"exponent too large (max {MAX_EXPONENT})")
        return _BINARY_OPS[type(node.op)](left, right)
    if isinstance(node, ast.UnaryOp) and type(node.op) in _UNARY_OPS:
        return _UNARY_OPS[type(node.op)](_eval(node.operand, variables))
    if isinstance(node, ast.Call):
        if not isinstance(node.func, ast.Name) or node.func.id not in _FUNCTIONS:
            raise CalculatorError("function not allowed")
        if node.keywords:
            raise CalculatorError("keyword arguments are not allowed")
        args = [_eval(a, variables) for a in node.args]
        return _FUNCTIONS[node.func.id](*args)
    raise CalculatorError(f"unsupported expression ({type(node).__name__})")


def safe_calculate(expression: str):
    """Evaluate one or more statements safely and return the last value."""
    expression = expression.strip().replace("^", "**")
    if not expression:
        raise CalculatorError("empty expression")
    if len(expression) > MAX_EXPR_LENGTH:
        raise CalculatorError("expression too long")

    # Normalise ";" and newlines into one statement per line (no stray indentation).
    statements = [s.strip() for s in expression.replace(";", "\n").splitlines()]
    source = "\n".join(s for s in statements if s)
    try:
        tree = ast.parse(source, mode="exec")
    except SyntaxError as exc:
        raise CalculatorError(f"syntax error: {exc.msg}") from exc

    variables: dict = {}
    result = None
    for stmt in tree.body:
        if isinstance(stmt, ast.Assign):
            if len(stmt.targets) != 1 or not isinstance(stmt.targets[0], ast.Name):
                raise CalculatorError("only simple assignments like x = 5 are allowed")
            name = stmt.targets[0].id
            if name in _FUNCTIONS or name in _CONSTANTS:
                raise CalculatorError(f"cannot assign to reserved name '{name}'")
            result = variables[name] = _eval(stmt.value, variables)
        elif isinstance(stmt, ast.Expr):
            result = _eval(stmt.value, variables)
        else:
            raise CalculatorError("only expressions and simple assignments are allowed")
    return result


@tool
def calculator(expression: str) -> str:
    """Evaluate a maths expression safely. Supports + - * / // % ** ( ), functions
    (sqrt, abs, round, min, max, sum, log, log10, exp, floor, ceil, sin, cos, tan)
    and constants (pi, e).

    For multi-step calculations, separate statements with ";" and use variables, e.g.
    "total = 31; today = 22; total - today". The last statement's value is returned.
    """
    try:
        value = safe_calculate(expression)
    except CalculatorError as exc:
        return f"Calculator error: {exc}"
    except ZeroDivisionError:
        return "Calculator error: division by zero"
    except (OverflowError, ValueError) as exc:
        return f"Calculator error: {exc}"

    if isinstance(value, float) and value.is_integer():
        value = int(value)
    elif isinstance(value, float):
        value = round(value, 10)
    return f"{expression.strip()} = {value}"
