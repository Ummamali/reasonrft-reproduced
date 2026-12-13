"""Shared training and inference protocol for the terminal counting tool."""

import json
import re

from counting.program import answer, plan, query_text

ARMS = ("vanilla", "prompt_only", "answer_only", "fixed_route", "policy")
PRIMARY_ARMS = ("vanilla", "policy")


def terms(question):
    program = plan(question)
    return [] if program is None else [f for _, f in program["terms"]]


def tool_prompt(question):
    filters = terms(question)
    instruction = "Return one final count as <answer>N</answer>."
    if filters:
        queries = "\n".join(f"{i}. {query_text(f)}" for i, f in enumerate(filters, 1))
        instruction += (
            "\nYou may instead call the counting tool with <tool>[N,...]</tool>. "
            "Use one nonnegative integer per question below, in order. Count in the ORIGINAL image, "
            "before any changes. The tool applies the changes and returns the final answer.\n" + queries
        )
    return f"{question}\n\n{instruction}"


def tagged(value):
    return f"<answer>{value}</answer>"


def call(counts):
    return f"<tool>{json.dumps(counts, separators=(',', ':'))}</tool>"


def resolve(question, raw):
    """Return scorer text, route, and tool execution status."""
    raw = raw.strip()
    if re.fullmatch(r"<answer>\d{1,3}</answer>", raw):
        return raw, "direct", False
    matched = re.fullmatch(r"<tool>(\[[\d,\s]*\])</tool>", raw)
    if matched:
        try:
            counts = json.loads(matched[1])
        except ValueError:
            return "", "invalid", False
        filters = terms(question)
        if filters and len(counts) == len(filters) and all(type(n) is int and 0 <= n <= 100 for n in counts):
            result = answer(question, dict(zip(filters, counts)))
            if result is not None:
                return tagged(result), "tool", True
    return "", "invalid", False
