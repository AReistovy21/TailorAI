"""Output constraints for a generation, each rendered as a GBNF grammar.

A new kind of constraint is a new class with a `gbnf()` method.
"""

import json
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from typing import Protocol

from app.core.errors import UnprocessableError

# Same shapes as llama.cpp's own JSON grammar; ws is bounded so the model cannot
# spend its whole budget on blanks. A newline inside parentheses is valid GBNF.
PRIMITIVE_RULES = r"""ws ::= | " " | "\n" [ \t]{0,20}
string ::= "\"" ( [^"\\\x7F\x00-\x1F] |
  "\\" ( ["\\/bfnrt] | "u" [0-9a-fA-F]{4} ) )* "\"" ws
number ::= "-"? ( "0" | [1-9] [0-9]* ) ( "." [0-9]+ )? ( [eE] [-+]? [0-9]+ )? ws
integer ::= "-"? ( "0" | [1-9] [0-9]* ) ws
boolean ::= ( "true" | "false" ) ws"""

MAX_DEPTH = 32
COMMA = '"," ws'
# Keywords that only describe a value and never change what is valid.
_ANNOTATIONS = frozenset({"title", "description", "$schema"})
_KEYWORDS = frozenset({"type", "properties", "required", "items", "enum"})

type _Rule = Callable[[Mapping[str, object], int], str]


class Constraint(Protocol):
    def gbnf(self) -> str:
        """The GBNF grammar the output must follow; raises constraint_invalid."""
        ...


def _invalid(message: str) -> UnprocessableError:
    return UnprocessableError("constraint_invalid", message)


@dataclass(frozen=True)
class Grammar:
    """A GBNF grammar given as text; the engine checks its syntax."""

    text: str

    def gbnf(self) -> str:
        if not self.text.strip():
            raise _invalid("The grammar is empty.")
        return self.text


@dataclass(frozen=True)
class JsonSchema:
    """A JSON Schema of the common subset, converted to GBNF."""

    schema: Mapping[str, object]

    def gbnf(self) -> str:
        return f"root ::= {_value(self.schema, 0)}\n{PRIMITIVE_RULES}"


def _literal(value: object) -> str:
    """A JSON value as a GBNF string literal."""
    text = json.dumps(value).replace("\\", "\\\\").replace('"', '\\"')
    return f'"{text}"'


def _value(schema: object, depth: int) -> str:
    if not isinstance(schema, Mapping):
        raise _invalid("Every schema must be a JSON object.")
    if depth > MAX_DEPTH:
        raise _invalid(f"The schema is nested deeper than {MAX_DEPTH} levels.")
    unknown = set(schema) - _KEYWORDS - _ANNOTATIONS
    if unknown:
        raise _invalid(f"Unsupported schema keywords: {sorted(unknown)}.")
    if "enum" in schema:
        return _enum(schema["enum"])
    kind = schema.get("type")
    rule = _TYPES.get(kind) if isinstance(kind, str) else None
    if rule is None:
        raise _invalid(f"Unsupported schema type: {kind!r}.")
    return rule(schema, depth)


def _enum(values: object) -> str:
    if not isinstance(values, list) or not values:
        raise _invalid("enum must be a non-empty list.")
    if any(isinstance(v, (dict, list)) for v in values):
        raise _invalid("enum values must be strings, numbers, booleans or null.")
    return f"( {' | '.join(_literal(v) for v in values)} ) ws"


def _array(schema: Mapping[str, object], depth: int) -> str:
    if "items" not in schema:
        raise _invalid("An array schema needs items.")
    item = _value(schema["items"], depth + 1)
    return f'"[" ws ( {item} ( {COMMA} {item} )* )? "]" ws'


def _optional(pairs: list[str]) -> str:
    return "".join(f" ( {COMMA} {pair} )?" for pair in pairs)


def _object(schema: Mapping[str, object], depth: int) -> str:
    properties = schema.get("properties")
    required = schema.get("required", [])
    if not isinstance(properties, Mapping):
        raise _invalid("An object schema needs properties.")
    if not isinstance(required, list) or not set(required) <= set(properties):
        raise _invalid("required must list names of properties.")
    pairs = {
        key: f'{_literal(key)} ws ":" ws {_value(sub, depth + 1)}'
        for key, sub in properties.items()
    }
    must = [pair for key, pair in pairs.items() if key in required]
    may = [pair for key, pair in pairs.items() if key not in required]
    if must:
        body = f" {COMMA} ".join(must) + _optional(may)
    elif may:
        # Any ordered subset: the first present property, then the later ones.
        starts = [pair + _optional(may[i + 1 :]) for i, pair in enumerate(may)]
        body = f"( {' | '.join(starts)} )?"
    else:
        return '"{" ws "}" ws'
    return f'"{{" ws {body} "}}" ws'


def _primitive(name: str) -> _Rule:
    return lambda _schema, _depth: name


_TYPES: dict[str, _Rule] = {
    "string": _primitive("string"),
    "number": _primitive("number"),
    "integer": _primitive("integer"),
    "boolean": _primitive("boolean"),
    "array": _array,
    "object": _object,
}
