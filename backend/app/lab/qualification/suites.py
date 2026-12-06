"""Built-in, versioned task suites of a qualification (P8.5).

A task seeds an empty work folder with a stub `solution.py` and a
`test_solution.py` the prompt does not mention; the harness edits the stub, the
gates score the result. Changing a task, its seeds or its tests means a new
suite version: scores of different versions are not comparable.
"""

from collections.abc import Mapping
from dataclasses import dataclass

_EDIT_ONLY = " Edit only solution.py; do not create other files."


@dataclass(frozen=True)
class Task:
    """One small coding job and how its result is tested."""

    id: str
    title: str
    prompt: str
    seed_files: Mapping[str, bytes]
    test_count: int
    solution_file: str = "solution.py"
    test_file: str = "test_solution.py"


@dataclass(frozen=True)
class Suite:
    id: str
    version: int
    title: str
    tasks: tuple[Task, ...]


_FIZZBUZZ_TESTS = b"""import unittest

from solution import fizzbuzz


class FizzBuzzTest(unittest.TestCase):
    def test_first_fifteen(self):
        self.assertEqual(
            fizzbuzz(15),
            ["1", "2", "Fizz", "4", "Buzz", "Fizz", "7", "8", "Fizz", "Buzz",
             "11", "Fizz", "13", "14", "FizzBuzz"],
        )

    def test_zero_is_empty(self):
        self.assertEqual(fizzbuzz(0), [])

    def test_negative_raises(self):
        with self.assertRaises(ValueError):
            fizzbuzz(-1)
"""

_PARSE_PAIRS_TESTS = b"""import unittest

from solution import parse_pairs


class ParsePairsTest(unittest.TestCase):
    def test_pairs_are_trimmed_and_split_on_the_first_equals(self):
        self.assertEqual(
            parse_pairs(" a = 1, b=2 ,url=x=y"), {"a": "1", "b": "2", "url": "x=y"}
        )

    def test_empty_segments_are_ignored(self):
        self.assertEqual(parse_pairs(""), {})
        self.assertEqual(parse_pairs("a=1,, ,"), {"a": "1"})

    def test_segment_without_equals_raises(self):
        with self.assertRaises(ValueError):
            parse_pairs("a=1,b")
"""

_STACK_TESTS = b"""import unittest

from solution import Stack


class StackTest(unittest.TestCase):
    def test_pop_returns_the_last_pushed(self):
        s = Stack()
        s.push(1)
        s.push("two")
        self.assertEqual(s.peek(), "two")
        self.assertEqual(s.pop(), "two")
        self.assertEqual(s.pop(), 1)

    def test_len_counts_items(self):
        s = Stack()
        self.assertEqual(len(s), 0)
        s.push(None)
        s.push(None)
        self.assertEqual(len(s), 2)

    def test_empty_pop_and_peek_raise_index_error(self):
        with self.assertRaises(IndexError):
            Stack().pop()
        with self.assertRaises(IndexError):
            Stack().peek()
"""

BASIC = Suite(
    id="basic",
    version=1,
    title="Basic Python tasks",
    tasks=(
        Task(
            id="fizzbuzz",
            title="FizzBuzz",
            prompt=(
                "In solution.py, implement fizzbuzz(n) returning a list of strings "
                "for the numbers 1 to n: 'Fizz' for multiples of 3, 'Buzz' for "
                "multiples of 5, 'FizzBuzz' for multiples of both, otherwise the "
                "number. fizzbuzz(0) is an empty list; a negative n raises "
                "ValueError." + _EDIT_ONLY
            ),
            seed_files={
                "solution.py": (
                    b"def fizzbuzz(n: int) -> list[str]:\n"
                    b"    raise NotImplementedError\n"
                ),
                "test_solution.py": _FIZZBUZZ_TESTS,
            },
            test_count=3,
        ),
        Task(
            id="parse_pairs",
            title="Key-value parser",
            prompt=(
                "In solution.py, implement parse_pairs(text) that parses "
                "comma-separated 'key=value' segments into a dict of strings. "
                "Keys and values are stripped of spaces; a value may contain '=' "
                "(split on the first one); blank segments are ignored; a segment "
                "without '=' raises ValueError." + _EDIT_ONLY
            ),
            seed_files={
                "solution.py": (
                    b"def parse_pairs(text: str) -> dict[str, str]:\n"
                    b"    raise NotImplementedError\n"
                ),
                "test_solution.py": _PARSE_PAIRS_TESTS,
            },
            test_count=3,
        ),
        Task(
            id="stack",
            title="Stack class",
            prompt=(
                "In solution.py, implement the class Stack with push(item), "
                "pop() returning the last pushed item, peek() returning it without "
                "removing it, and len(stack) giving the number of items. pop() and "
                "peek() on an empty stack raise IndexError." + _EDIT_ONLY
            ),
            seed_files={
                "solution.py": (
                    b"class Stack:\n"
                    b"    def push(self, item: object) -> None:\n"
                    b"        raise NotImplementedError\n\n"
                    b"    def pop(self) -> object:\n"
                    b"        raise NotImplementedError\n\n"
                    b"    def peek(self) -> object:\n"
                    b"        raise NotImplementedError\n\n"
                    b"    def __len__(self) -> int:\n"
                    b"        raise NotImplementedError\n"
                ),
                "test_solution.py": _STACK_TESTS,
            },
            test_count=3,
        ),
    ),
)

SUITES: dict[str, Suite] = {BASIC.id: BASIC}


def get_suite(suite_id: str) -> Suite | None:
    return SUITES.get(suite_id)
