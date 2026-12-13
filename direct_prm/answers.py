"""Recognize usable answers and apply the frozen fallback rule."""
import re

from .settings import COMPACT_TOKENS, MAX_NEW_TOKENS

def parse_answer(reply, group):
    text = reply["text"]
    answers = re.findall(r"<answer>\s*([^<>\n]+?)\s*</answer>", text, re.I)
    if len(answers) != 1:
        return None, "truncated" if reply["output_tokens"] >= MAX_NEW_TOKENS else "invalid"
    answer = answers[0].strip()
    if answer.casefold() == "unknown":
        return None, "abstain"
    if group == "choice":
        if not re.fullmatch("[A-D]", answer, re.I):
            return None, "invalid"
        return answer.upper(), "valid"
    if len(answer) > 160 or not (re.search(r"\d|[??]", answer) or re.search(r"\\(?:pi|sqrt)", answer)):
        return None, "invalid"
    return answer, "valid"

def compact_answer(reply, group):
    first_lines = reply["text"].lstrip().splitlines()
    first = first_lines[0].strip() if first_lines else ""
    match = re.fullmatch(r"Answer:\s*(.+)", first, re.I)
    if match:
        answer = match[1].strip()
        if group == "choice":
            choice = re.fullmatch(r"\(?([A-D])\)?[.)]?", answer, re.I)
            if choice:
                answer = choice[1]
        elif len(first_lines) == 1 and reply["output_tokens"] >= COMPACT_TOKENS:
            return None, "truncated"
        return parse_answer({**reply, "text": f"<answer>{answer}</answer>"}, group)
    note = dict(reply)
    if note["output_tokens"] >= COMPACT_TOKENS:
        note["output_tokens"] = MAX_NEW_TOKENS
    return parse_answer(note, group)


def missing_arms(row, replies):
    if replies.get("direct") is None:
        return ("direct",)
    if parse_answer(replies["direct"], row["group"])[0] is not None:
        return ()
    return tuple(arm for arm in ("retry", "compact") if replies.get(arm) is None)


def final_case(row, replies, scorer):
    group = row["group"]
    answer, state = parse_answer(replies["direct"], group)
    retry, retry_state = parse_answer(replies["retry"], group) if replies["retry"] else (None, "not called")
    compact, compact_state = compact_answer(replies["compact"], group) if replies["compact"] else (None, "not called")

    def correct(value):
        return value is not None and bool(scorer(f"<answer>{value}</answer>", row["gold"]))

    grades = dict(row["correct"])
    direct_ok = correct(answer)
    grades.update(
        direct=direct_ok, qwen_retry=direct_ok if answer is not None else correct(retry),
        qwen_compact_retry=direct_ok if answer is not None else correct(compact),
        vote_fallback=direct_ok if answer is not None else grades["vote"],
        prm_fallback=direct_ok if answer is not None else grades["prm"],
    )
    return {**row, "correct": grades, "responses": replies,
            "direct": answer, "direct_state": state, "retry": retry, "retry_state": retry_state,
            "compact": compact, "compact_state": compact_state}
