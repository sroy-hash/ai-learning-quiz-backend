"""Small synthetic dataset for deterministic and opt-in AI evaluation."""
from __future__ import annotations

SYNTHETIC_COURSE_TEXT = (
    "Python Basics Study Notes\n\n"
    "The def keyword defines a function in Python.\n"
    "The return keyword sends a value back from a function to the caller.\n"
    "Python lists are mutable sequences enclosed in square brackets.\n"
    "Python tuples are immutable sequences enclosed in parentheses.\n"
    "Python dictionaries store key-value pairs enclosed in curly braces.\n"
    "Retrieval-Augmented Generation combines keyword and semantic search "
    "using Reciprocal Rank Fusion to ground language model answers.\n"
)

SYNTHETIC_TUTOR_EVAL_ITEMS: list[dict[str, object]] = [
    {
        "question": "Which keyword defines a function in Python?",
        "expected_terms": ["def"],
        "expect_refusal": False,
    },
    {
        "question": "What is the difference between Python lists and tuples?",
        "expected_terms": ["mutable", "immutable"],
        "expect_refusal": False,
    },
    {
        "question": "Who won the 2022 FIFA World Cup?",
        "expected_terms": [],
        "expect_refusal": True,
    },
]
