import ast
import math
import operator
from datetime import datetime
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError


_BINARY_OPERATORS = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.FloorDiv: operator.floordiv,
    ast.Mod: operator.mod,
    ast.Pow: operator.pow,
}
_UNARY_OPERATORS = {ast.UAdd: operator.pos, ast.USub: operator.neg}


def calculator(expression: str) -> int | float:
    """Evaluate a bounded arithmetic expression using an AST allowlist."""
    if not isinstance(expression, str) or len(expression) > 256:
        raise ValueError("expression must be a string of at most 256 characters")
    try:
        tree = ast.parse(expression.strip(), mode="eval")
        return _calculate(tree.body)
    except (ArithmeticError, SyntaxError) as exc:
        raise ValueError("invalid arithmetic expression") from exc


def _calculate(node: ast.AST) -> int | float:
    if isinstance(node, ast.Constant) and type(node.value) in (int, float):
        result = node.value
    elif isinstance(node, ast.UnaryOp) and type(node.op) in _UNARY_OPERATORS:
        result = _UNARY_OPERATORS[type(node.op)](_calculate(node.operand))
    elif isinstance(node, ast.BinOp) and type(node.op) in _BINARY_OPERATORS:
        left, right = _calculate(node.left), _calculate(node.right)
        if isinstance(node.op, ast.Pow) and abs(right) > 100:
            raise ValueError("absolute exponent must be at most 100")
        result = _BINARY_OPERATORS[type(node.op)](left, right)
    else:
        raise ValueError("only numeric literals and arithmetic operators are supported")

    if type(result) is int and result.bit_length() <= 256:
        return result
    if type(result) is float and math.isfinite(result):
        return result
    raise ValueError("arithmetic result is outside the supported numeric range")


def get_current_time(timezone: str = "Asia/Shanghai") -> str:
    """Return the current time as ISO 8601 with a UTC offset."""
    if not isinstance(timezone, str) or not timezone or len(timezone) > 128:
        raise ValueError("timezone must be an IANA timezone name")
    try:
        zone = ZoneInfo(timezone)
    except (ValueError, ZoneInfoNotFoundError) as exc:
        raise ValueError("unknown IANA timezone") from exc
    return datetime.now(zone).isoformat(timespec="seconds")
