from datetime import datetime, timedelta

import pytest

from agent_rag.tools import calculator, get_current_time


@pytest.mark.parametrize(("expression", "result"), [
    (" -2 * (3 + 4) ", -14),
    ("7 / 2", 3.5),
    ("7 // 2 + 7 % 2", 4),
])
def test_calculator_arithmetic(expression, result) -> None:
    assert calculator(expression) == result


@pytest.mark.parametrize("expression", [
    "abs(-1)", "(1).__class__", "x + 1", "True + 1", "[1]",
    "2 ** (2 ** 100)", "1e500", "(-1) ** 0.5", "1 / 0", "1" * 257,
])
def test_calculator_rejects_unsupported_or_unbounded_expressions(expression) -> None:
    with pytest.raises(ValueError):
        calculator(expression)


def test_current_time_supports_explicit_timezone() -> None:
    assert datetime.fromisoformat(get_current_time("UTC")).utcoffset() == timedelta(0)
    with pytest.raises(ValueError, match="unknown IANA timezone"):
        get_current_time("Invalid/Zone")
