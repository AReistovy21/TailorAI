"""Safe expressions for router conditions and loop exits, evaluated over a dict.

Allowed: literals (numbers, strings, booleans, None, lists, tuples), dotted
paths and `x['key']` lookups into dicts, comparisons, `in`, `and`, `or`, `not`.
Everything else (calls, arithmetic, comprehensions, lambdas, names or keys
starting with `_`) raises `ExpressionError`. Only dict lookups, never `getattr`.
"""

import ast
from collections.abc import Mapping

MAX_LENGTH = 500


class ExpressionError(ValueError):
    """The expression is not allowed, does not parse or cannot be evaluated."""


def parse(expression: str) -> ast.expr:
    """Parse an expression (length and syntax only; forms are checked on evaluation)."""
    if len(expression) > MAX_LENGTH:
        raise ExpressionError(f"expression longer than {MAX_LENGTH} characters")
    try:
        tree = ast.parse(expression, mode="eval")
    except (SyntaxError, ValueError, RecursionError, MemoryError) as exc:
        raise ExpressionError("expression does not parse") from exc
    return tree.body


def check(expression: str) -> None:
    """Refuse an expression that uses a construct outside the whitelist."""
    for node in ast.walk(parse(expression)):
        if not isinstance(node, _ALLOWED):
            raise ExpressionError(f"'{type(node).__name__}' is not allowed")
        name = node.attr if isinstance(node, ast.Attribute) else None
        name = node.id if isinstance(node, ast.Name) else name
        if name is not None:
            _key(name)


def evaluate(expression: str, context: Mapping[str, object]) -> object:
    """Evaluate `expression` over `context`; raise `ExpressionError` if refused."""
    check(expression)
    try:
        return _eval(parse(expression), context)
    except RecursionError as exc:
        raise ExpressionError("expression nested too deeply") from exc


_ALLOWED = (
    ast.Constant,
    ast.List,
    ast.Tuple,
    ast.Name,
    ast.Load,
    ast.Attribute,
    ast.Subscript,
    ast.UnaryOp,
    ast.Not,
    ast.USub,
    ast.BoolOp,
    ast.And,
    ast.Or,
    ast.Compare,
    ast.Eq,
    ast.NotEq,
    ast.Lt,
    ast.LtE,
    ast.Gt,
    ast.GtE,
    ast.In,
    ast.NotIn,
)


def _key(key: object) -> object:
    if isinstance(key, str) and key.startswith("_"):
        raise ExpressionError(f"name '{key}' is not allowed")
    return key


def _lookup(container: object, key: object) -> object:
    if not isinstance(container, Mapping) or key not in container:
        raise ExpressionError(f"unknown path '{key}'")
    return container[key]


def _eval(node: ast.expr, ctx: Mapping[str, object]) -> object:
    match node:
        case ast.Constant(value=value) if value is None or isinstance(
            value, bool | int | float | str
        ):
            return value
        case ast.List(elts=elts) | ast.Tuple(elts=elts):
            return [_eval(e, ctx) for e in elts]
        case ast.Name(id=name):
            return _lookup(ctx, _key(name))
        case ast.Attribute(value=value, attr=attr):
            return _lookup(_eval(value, ctx), _key(attr))
        case ast.Subscript(value=value, slice=ast.Constant(value=key)) if isinstance(
            key, str | int
        ):
            return _lookup(_eval(value, ctx), _key(key))
        case ast.UnaryOp(op=ast.Not(), operand=operand):
            return not _eval(operand, ctx)
        case ast.UnaryOp(op=ast.USub(), operand=ast.Constant(value=value)) if (
            isinstance(value, int | float) and not isinstance(value, bool)
        ):
            return -value
        case ast.BoolOp(op=ast.And(), values=values):
            result: object = True
            for v in values:
                result = _eval(v, ctx)
                if not result:
                    break
            return result
        case ast.BoolOp(op=ast.Or(), values=values):
            result = False
            for v in values:
                result = _eval(v, ctx)
                if result:
                    break
            return result
        case ast.Compare(left=left, ops=ops, comparators=comparators):
            current = _eval(left, ctx)
            for op, right_node in zip(ops, comparators, strict=True):
                right = _eval(right_node, ctx)
                if not _compare(op, current, right):
                    return False
                current = right
            return True
    raise ExpressionError(f"'{type(node).__name__}' is not allowed here")


def _compare(op: ast.cmpop, a: object, b: object) -> bool:
    match op:
        case ast.Eq():
            return a == b
        case ast.NotEq():
            return a != b
        case ast.In() | ast.NotIn():
            if not isinstance(b, list | Mapping) and not (
                isinstance(a, str) and isinstance(b, str)
            ):
                raise ExpressionError("'in' needs a list, a dict or two strings")
            try:
                found = a in b
            except TypeError as exc:  # an unhashable key looked up in a dict
                raise ExpressionError("'in' cannot look up this value") from exc
            return found if isinstance(op, ast.In) else not found
    if isinstance(a, int | float) and isinstance(b, int | float):
        return _order(op, a, b)
    if isinstance(a, str) and isinstance(b, str):
        return _order(op, a, b)
    raise ExpressionError("only two numbers or two strings can be ordered")


def _order[T: (float, str)](op: ast.cmpop, a: T, b: T) -> bool:
    match op:
        case ast.Lt():
            return a < b
        case ast.LtE():
            return a <= b
        case ast.Gt():
            return a > b
        case ast.GtE():
            return a >= b
    raise ExpressionError(f"'{type(op).__name__}' is not allowed")
