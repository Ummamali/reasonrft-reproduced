"""Train the MLP with cross-validation, use its scores to choose among the 5 answers, and compare.

The MLP gives each reply a score. It is trained so that, for the same question, right replies score higher than wrong
ones. Each reply then counts in the vote with weight exp(score), so an answer wins by being common, trusted, or both.

Every score used in the comparison comes from MLPs that never saw that question.
"""
import csv
import json
from collections import Counter, defaultdict

from improvement.report import final_answer, sign_test, vote
from reason_rft.scoring import percent

from .data import key, labels, questions, replies
from .features import load_features
from .settings import (DROPOUT, FIRST_RUN, FOLDS, HIDDEN, LAYERS, LEARNING_RATE, MAX_EPOCHS, RESULTS, RUN, SEEDS, SPLITS,
                       VALIDATION, VOTE_PASSES, WEIGHT_DECAY)

BASELINE = "Single answer (baseline)"
MAJORITY = "Majority vote"
CONFIDENCE = "Confidence-weighted vote (model's own probability)"
MAIN = "MLP-weighted vote"
CEILING = "Ceiling: one of the 5 is right"


# ---------------------------------------------------------------- training
def pairs_within_questions(rows, question_of, y):
    """(right reply, wrong reply) index pairs, both from the same question, among the given rows."""
    import numpy as np
    by_question = defaultdict(lambda: ([], []))
    for r in rows:
        by_question[question_of[r]][0 if y[r] else 1].append(r)
    pairs = [(a, b) for right, wrong in by_question.values() for a in right for b in wrong]
    return np.array(pairs, dtype=np.int64).reshape(-1, 2)


def fit_and_score(x, y, question_of, train, test, seed, hidden):
    """Train one scorer on the train rows and return its scores for the test rows.

    hidden=0 gives a linear scorer. All scores start at 0, which makes the weighted vote a plain majority vote, and
    training keeps the point (the start included) with the best pairwise loss on held-out training questions.
    So a scorer that learns nothing useful falls back to the majority vote instead of adding noise.
    """
    import numpy as np
    import torch
    torch.manual_seed(seed)
    device = "cuda" if torch.cuda.is_available() else "cpu"

    ids = np.unique(question_of[train])
    held = set(np.random.default_rng(seed).choice(ids, int(len(ids) * VALIDATION), replace=False))
    fit_rows = np.array([r for r in train if question_of[r] not in held])
    val_rows = np.array([r for r in train if question_of[r] in held])
    fit_pairs = torch.tensor(pairs_within_questions(fit_rows, question_of, y), device=device)
    val_pairs = torch.tensor(pairs_within_questions(val_rows, question_of, y), device=device)

    data = torch.tensor(x, dtype=torch.float32, device=device)
    mean, std = data[fit_rows].mean(0), data[fit_rows].std(0) + 1e-6
    data = (data - mean) / std
    if hidden:
        model = torch.nn.Sequential(torch.nn.Dropout(DROPOUT), torch.nn.Linear(x.shape[1], hidden), torch.nn.GELU(),
                                    torch.nn.Dropout(DROPOUT), torch.nn.Linear(hidden, 1))
    else:
        model = torch.nn.Sequential(torch.nn.Dropout(DROPOUT), torch.nn.Linear(x.shape[1], 1))
    torch.nn.init.zeros_(model[-1].weight)  # every reply starts with score 0: the plain majority vote
    torch.nn.init.zeros_(model[-1].bias)
    model = model.to(device)
    optimizer = torch.optim.AdamW(model.parameters(), lr=LEARNING_RATE, weight_decay=WEIGHT_DECAY)

    def loss(pairs):
        s = model(data).squeeze(1)
        return torch.nn.functional.softplus(-(s[pairs[:, 0]] - s[pairs[:, 1]])).mean()  # -log P(right ranks first)

    # The starting point (plain vote) is kept unless training lowers the loss on held-out questions.
    model.eval()
    with torch.no_grad():
        best, best_state = loss(val_pairs).item(), {k: v.clone() for k, v in model.state_dict().items()}
    for _ in range(MAX_EPOCHS):
        model.train()
        optimizer.zero_grad()
        loss(fit_pairs).backward()
        optimizer.step()
        model.eval()
        with torch.no_grad():
            val_loss = loss(val_pairs).item()
        if val_loss < best:
            best, best_state = val_loss, {k: v.clone() for k, v in model.state_dict().items()}
    model.load_state_dict(best_state)
    model.eval()
    with torch.no_grad():
        return model(data[test]).squeeze(1).cpu().numpy()


def cross_validated_scores(x, y, question_of, hidden, splits=SPLITS, seeds=SEEDS):
    """A score for every reply, averaged over fold splits and seeds, each from scorers that never saw its question.

    Also returns the scores of each fold split alone, to show how much the result moves between splits.
    """
    import numpy as np
    ids = np.unique(question_of)
    per_split = []
    for split in splits:
        fold_of = dict(zip(ids, np.random.default_rng(100 + split).permutation(len(ids)) % FOLDS))
        fold = np.array([fold_of[i] for i in question_of])
        scores = np.zeros(len(y))
        for f in range(FOLDS):
            train, test = np.flatnonzero(fold != f), np.flatnonzero(fold == f)
            scores[test] = np.mean([fit_and_score(x, y, question_of, train, test, seed, hidden) for seed in seeds],
                                   axis=0)
        per_split.append(scores)
    return np.mean(per_split, axis=0), per_split


def shuffled_within_questions(y, question_of, seed=0):
    """Labels shuffled among the replies of each question. A scorer trained on these should gain nothing."""
    import numpy as np
    rng, out = np.random.default_rng(seed), y.copy()
    for i in np.unique(question_of):
        rows = np.flatnonzero(question_of == i)
        out[rows] = y[rng.permutation(rows)]
    return out


# ---------------------------------------------------------------- measuring
def within_question_auc(score, right, groups):
    """Over pairs of a right and a wrong reply to the same question: how often the right one scores higher.

    0.5 = no help in choosing, 1 = always picks right. groups: lists of keys, one list per question.
    """
    won = total = 0
    for group in groups:
        for a in group:
            for b in group:
                if right[a] and not right[b]:
                    total += 1
                    won += 1 if score[a] > score[b] else 0.5 if score[a] == score[b] else 0
    return round(won / total, 4) if total else None


def weighted_vote(records, weights):
    """The answer with the largest total weight. Ties go to the earlier reply."""
    totals = Counter()
    for record, weight in zip(records, weights):
        if final_answer(record) is not None:
            totals[final_answer(record)] += weight
    if not totals:
        return 0
    best = max(totals.values())
    return next(n for n, r in enumerate(records) if final_answer(r) is not None and totals[final_answer(r)] == best)


def columns_of(questions):
    """{column: question numbers}, as in the tracker. VC-DS: DS-D (1 step) and DS-M (add-sub, 2 steps).
    VC-ID: one column per question type."""
    groups = sorted({q["group"] for q in questions})
    if "add-sub" in groups:
        return {"DS-D": {q["i"] for q in questions if q["group"] != "add-sub"},
                "DS-M": {q["i"] for q in questions if q["group"] == "add-sub"}}
    return {g: {q["i"] for q in questions if q["group"] == g} for g in groups}


def question_splits():
    """The first run also reports its 800 test questions (its vote was chosen on the other 200). The other runs
    use settings fixed in advance, so all 1000 questions are test questions."""
    found = [("all 1000", lambda i: True)]
    return found + [("test 800", lambda i: i % 5 != 0)] if RUN == FIRST_RUN else found


def compare(points, ids, columns):
    """Score each method on the given questions, with sign tests against the baseline and the majority vote."""
    rows = []
    for method, p in points.items():
        row = {"method": method, "Overall": percent([p[i] for i in ids])}
        row.update({name: percent([p[i] for i in ids if i in members]) for name, members in columns.items()})
        for against in (BASELINE, MAJORITY):
            if method not in (against, CEILING):
                better = sum(p[i] > points[against][i] for i in ids)
                worse = sum(p[i] < points[against][i] for i in ids)
                row[f"vs {against}"] = f"+{better} -{worse} p {sign_test(better, worse):.4f}"
        rows.append(row)
    return rows


# ---------------------------------------------------------------- main
def train_and_report():
    import numpy as np
    right, found = labels(), replies()
    keys, feats, logprob = load_features()
    y = np.array([right[k] for k in keys], dtype=np.float32)
    question_of = np.array([int(k.split(":")[0]) for k in keys])
    x = feats.reshape(len(keys), -1).astype(np.float32)
    groups = defaultdict(list)
    for k in keys:
        groups[int(k.split(":")[0])].append(k)
    mixed_questions = sum(0 < sum(right[k] for k in g) < len(g) for g in groups.values())
    print(f"{len(keys)} replies ({y.mean():.0%} right). Questions with both right and wrong replies, "
          f"the only ones the MLP learns from: {mixed_questions} of {len(groups)}.")

    print("Training, a few minutes...", flush=True)
    runs = {"MLP": cross_validated_scores(x, y, question_of, HIDDEN),
            "Linear": cross_validated_scores(x, y, question_of, 0),
            "MLP, labels shuffled (control)": cross_validated_scores(
                x, shuffled_within_questions(y, question_of), question_of, HIDDEN)}
    for j, layer in enumerate(LAYERS):  # which layer knows most? one split, one seed
        runs[f"MLP, layer {layer} only"] = cross_validated_scores(
            feats[:, j, :].astype(np.float32), y, question_of, HIDDEN, splits=SPLITS[:1], seeds=SEEDS[:1])
    score = {name: dict(zip(keys, s)) for name, (s, _) in runs.items()}
    score["Model's own answer probability"] = dict(zip(keys, logprob))
    agreement = {}
    for i in groups:
        counts = Counter(final_answer(found[n][i]) for n in VOTE_PASSES)
        for n in VOTE_PASSES:
            agreement[key(i, n)] = counts[final_answer(found[n][i])]
    score["Agreement (how many of 5 give the same answer)"] = agreement

    # How well each signal ranks a right reply above a wrong one, among the 5 voted replies of a question.
    vote_groups = [[key(i, n) for n in VOTE_PASSES if key(i, n) in score["MLP"]] for i in groups]
    signal = {name: within_question_auc(s, right, vote_groups) for name, s in score.items()}
    print("\nRanking a right reply above a wrong one to the same question (0.5 = no help, 1 = perfect):")
    for name, value in signal.items():
        print(f"  {name:50} {value}")

    # Choose among the 5 answers in different ways and score the result.
    def point_by_score(i, s):
        """Right or wrong, after a vote where each reply counts exp(its score)."""
        records = [found[n][i] for n in VOTE_PASSES]
        values = [s.get(key(i, n), -np.inf) for n in VOTE_PASSES]  # replies without an answer get no score
        top = max(values)
        weights = [float(np.exp(v - top)) if np.isfinite(v) else 0.0 for v in values]
        return right[key(i, VOTE_PASSES[weighted_vote(records, weights)])]

    def point_by_vote(i):
        records = [found[n][i] for n in VOTE_PASSES]
        return right[key(i, VOTE_PASSES[weighted_vote(records, [1.0] * len(records))])]

    all_q = questions()
    weighted = {CONFIDENCE: score["Model's own answer probability"], MAIN: score["MLP"],
                "Linear-weighted vote": score["Linear"],
                "MLP-weighted vote, labels shuffled (control)": score["MLP, labels shuffled (control)"]}
    points = {BASELINE: {q["i"]: right[key(q["i"], "original")] for q in all_q},
              MAJORITY: {q["i"]: point_by_vote(q["i"]) for q in all_q}}
    for name, s in weighted.items():
        points[name] = {q["i"]: point_by_score(q["i"], s) for q in all_q}
    points[CEILING] = {q["i"]: max(right[key(q["i"], n)] for n in VOTE_PASSES) for q in all_q}

    # The majority vote here must match improvement/report.py.
    check = {q["i"]: right[key(q["i"], VOTE_PASSES[[found[n][q["i"]] for n in VOTE_PASSES].index(
        vote([found[n][q["i"]] for n in VOTE_PASSES]))])] for q in all_q}
    assert check == points[MAJORITY], "majority vote differs from improvement/report.py"

    columns = columns_of(all_q)
    results = {}
    for split, keep in question_splits():
        ids = [q["i"] for q in all_q if keep(q["i"])]
        results[split] = compare(points, ids, columns)
        print(f"\n{split} questions:")
        for row in results[split]:
            print("  " + " | ".join(f"{k} {v}" for k, v in row.items()))

    # Is the main result stable? The MLP-weighted vote with the scores of each fold split alone.
    stability = [percent([point_by_score(q["i"], dict(zip(keys, s))) for q in all_q]) for s in runs["MLP"][1]]
    print(f"\n{MAIN} on all 1000 questions, each fold split alone: {stability}")

    data = {"run": RUN, "replies": len(keys), "questions with mixed replies": mixed_questions,
            "signal (within-question AUC)": signal, "results": results, "fold splits alone": stability,
            "settings": {"layers": LAYERS, "folds": FOLDS, "splits": SPLITS, "seeds": SEEDS, "hidden": HIDDEN,
                         "dropout": DROPOUT, "learning rate": LEARNING_RATE, "weight decay": WEIGHT_DECAY}}
    (RESULTS / "report.json").write_text(json.dumps(data, indent=1), encoding="utf-8")
    with (RESULTS / "report.csv").open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=["questions"] + list(results["all 1000"][2]))
        writer.writeheader()
        for split, rows in results.items():
            writer.writerows({"questions": split, **row} for row in rows)
    print(f"\nSaved report.json and report.csv in {RESULTS}")
