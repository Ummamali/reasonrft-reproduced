# novelty: guide for AI agents

novelty is the web application in this directory and the main control center. When the user says "novelty app", they mean this web application. Read this before adding or changing anything in the tracker. Setup and code layout are in [README.md](README.md).

## What it is

A dashboard where the user follows a research project: which ideas exist, what grew out of what, which are only
discussed, which have a pilot, which have a full evaluation, and what came out. **You keep it up to date. The user
reads it.**

- A **task** is one line of work (a benchmark, a problem, a research question). Each task is a tab.
- An **idea** is one method or hypothesis tried on a task. Each idea is a node in the task's graph.
- The **task tree** is a second view: the task, its test sets, their question types, example inputs and scores.

## The command line (preferred for changes)

`novelty/backend/cli.py` changes ideas safely: every change is validated (fields, verdicts, parents, cycles) and nothing
is written if it fails. It keeps the files' layout, so a change shows as a small diff.

```
python novelty/backend/cli.py check                                   validate everything, then list what needs attention
python novelty/backend/cli.py show <task> [<idea>]
python novelty/backend/cli.py new-idea <task> <id> --title "..." --parent base --criterion "..." --edge "..." --why "..."
python novelty/backend/cli.py set <task> <idea> stage="Full run" tested=1000 verdict=pro outcome=met next=
python novelty/backend/cli.py add-result <task> <idea> "2B DS, 800 q" 61.5 --ref 54.0 --ref-name "majority vote" --wl "+30 -15" --p 0.036
python novelty/backend/cli.py best <task> <idea>
```

`set` reads values as JSON when they parse (`1000`, `true`, `["a", "b"]`) and as text otherwise; `field=` removes an
optional field. Edit the JSON by hand only for what the CLI does not cover (tasks, `task.json`, `project.json`), then
run `check`.

## How you interact with it

**There is no write API.** The REST API is read-only (any method other than GET returns 405). You save tasks, ideas and
results by editing JSON files:

```
data/project.json        optional: project title and wording of the interface
data/tasks.json          ["task_a", "task_b"]    task ids, in tab order
data/<task>/task.json    one task
data/<task>/ideas.json   a list of that task's ideas
```

Files are read on every request, so an edit shows after a page reload. No restart or rebuild is needed.

- Read files as UTF-8. Make targeted edits and do not reformat the rest of a file.
- Unknown field names are rejected by the validation, so do not invent fields.
- Validate after every edit, from `novelty/backend`: `python -m unittest test_api`

To start the server: `python novelty/backend/app.py` (http://127.0.0.1:8000, `--port` to change). Check whether it is
already running first. To read through the API: `GET /api/project`, `/api/tasks`, `/api/ideas` (every idea, with its `task`), `/api/tasks/{task}`, `/api/tasks/{task}/ideas`,
`/api/tasks/{task}/ideas/{idea}`; the schema is at `/api/docs`.

## What the user sees

- **Overview** (`/overview`, the start page): totals, results per task (from each task's `achieved` rows), a pipeline
  board of ideas by `stage`, Next steps (ideas with `next`) and recent activity (by `date`).
- **Idea graph** per task (`/<task>`): search, verdict and tag filters, and the details of an idea. The same ideas as a
  sortable table: `/<task>#table`. Pressing `?` lists the keyboard shortcuts.
  `/<task>#idea=<id>` opens one idea; use such links when you report to the user.
- **Task tree** (`/<task>#tree`).
- **Needs attention** (on the overview, and in an idea's details): checks run on every load (`GET /api/attention`):
  stale plans, paths in `code`/`results` that do not exist, a best idea the task summary does not show, a verdict with
  nothing tested, a planned idea with no `criterion`, an outcome left `pending`. After editing the data, read
  `/api/attention` and fix what it reports.
- **Since your last visit**, **What we learned** (the `unp` ideas and their `final`), and the **Glossary**.
- **Reports**: `/api/report.md` (whole project) and `/api/tasks/<task>/report.md`, Markdown made from the same data.
  `/api/digest.md?days=7` lists what happened in the last days (by idea date) and the next steps: use it to
  prepare a progress update. Give ideas full dates (`2027-01-15`) so they appear in it.
  Read them for a quick summary of the state of the project.

So the overview is only right if you keep `stage`, `verdict`, `date`, `next`, `best` and the `achieved` rows current.

## An idea

```json
{
  "id": "rerank",
  "title": "Rerank the candidates",
  "verdict": "idea",
  "parents": ["base"],
  "edge": "right answer often sampled",
  "edgeWhy": "The correct answer is among the samples far more often than it is picked.",
  "date": "2027-01-15",
  "tested": 0,
  "stage": "Planned",
  "scope": "Pilot on 200 dev questions. The remaining 800 only if the pilot passes and the user agrees.",
  "summary": "A scorer picks one of 5 sampled answers. Go-on rule: beats the majority vote on the pilot.",
  "experiments": [],
  "final": "Not run yet.",
  "code": [],
  "results": []
}
```

All fields are required except `best`, `edge`, `edgeWhy`, `criterion`, `outcome`, `effort`, `impact`, `next`, `tags` and
`links`.

| Field | Meaning |
|---|---|
| `id` | Unique within the task. Never change it: other ideas point to it |
| `title` | Short; it must fit on two lines of a small node |
| `verdict` | One of the five below |
| `parents` | Ids of the ideas this one grew out of. `[]` only for a root. No cycles |
| `edge`, `edgeWhy` | Short arrow label, and why this idea followed its parent (shown on hover) |
| `date` | Text, e.g. `2027-01-15` |
| `tested` | How many units (see `unit` in the project file) the idea has been run on, as an integer |
| `testedByModel` | Optional counts keyed by model. For tasks with `totalByModel`, update these alongside `tested`; the counts must sum to `tested`. Count each question once per evaluated model. |
| `testedByModelSet` | Optional counts keyed by model, with one count per immediate test set in `about.sets` order. Each list must sum to the corresponding `testedByModel` count. |
| `stage` | One of the project's `stages` (see the project file), so it lands in the right pipeline column |
| `scope` | What was or will be run, on which models and data, and what was left out |
| `summary` | The method, and any success rule fixed before running |
| `experiments` | Result rows, see below |
| `final` | The conclusion so far, in plain words, including why it failed if it did |
| `code`, `results` | Paths relative to the project root. List only paths that exist |
| `best` | `true` on the idea with the best result so far; remove it from the previous one |
| `criterion` | The success rule, written **before** the run, e.g. "beats the majority vote on the 800 test questions (sign test)" |
| `outcome` | `met`, `not met` or `pending`: whether the criterion held. Set it when the result is in; never edit `criterion` after |
| `effort`, `impact` | `low`, `medium` or `high`: rough cost to test it, and expected gain. They rank the overview's Backlog |
| `next` | The next planned step, one sentence. Shown under Next steps on the overview. Remove it once done |
| `tags` | Short labels for filtering the graph, e.g. `["7B", "analysis"]` |
| `links` | `[{"label": "Kaggle run", "url": "https://..."}]`: notebooks, runs, papers, discussions |

| Verdict | Use when |
|---|---|
| `base` | The baseline or reproduction every other idea is compared with |
| `idea` | Discussed or planned, no results yet |
| `pro` | Results are good: iterate on it |
| `neu` | Mixed, small or unconfirmed gain |
| `unp` | Negative result |

### Experiment rows

Each row is a list of exactly 7 items:

```
[label, score, reference score, reference name, wins-losses, p, delta]
["Dev, 200 q: reranker", 61.5, 54.0, "majority vote", "+30 −15", "0.036", null]
```

- `score` and `reference score` are numbers shown with one decimal, so use a 0 to 100 scale. `score` may be a string
  (`"≈ MLP"`) and the reference score may be `null`.
- `wins-losses` and `p` are strings, `""` if not computed.
- `delta` is `null` to show score minus reference, or a string such as `"+2.75"`. A leading `+` is coloured as a gain
  and a leading `−` as a loss, so for a lower-is-better metric write the delta yourself and say so in the label.

## A task

```json
{
  "title": "Question answering",
  "total": 2000,
  "size": "2 sets × 1000 questions",
  "about": {
    "line": "Answer a question about a short passage.",
    "examples": [
      {"title": "Lookup", "images": [], "question": "Passage ... Who wrote the letter?", "answer": "Ada"}
    ],
    "sets": [["In-domain (ID)", "MySet-dev", "1,000 questions", "Same source as the training data."]],
    "setExamples": [{"images": [], "question": "Passage ... When was it sent?", "answer": "1843"}],
    "achieved": [{"rows": [["2B", 71.0, 70.4, null, ""]], "note": ""}],
    "groups": []
  }
}
```

- The task id is its folder name and its entry in `tasks.json`; do not put `id` in the file. Use letters, digits and
  underscores.
- `total` is required: all units across the sets and models. `size` is the text shown for it.
- `totalByModel` is optional. Give each model's total across all test sets. The idea detail uses those totals with
  `testedByModel` for individual bars. Ideas with only an aggregate count can still display it.
- `sets` needs at least one entry. `sets`, `setExamples` and `achieved` have the same length and order.
- `about.setTotals` optionally gives the question count per model for each entry in `sets`, in the same order.
- An `achieved` row is `[model, published score, our reproduced score, our best score or null, method of the best]`.
  Use `null` for a score that does not exist.
- `groups` is optional: one list per set, each entry `{"name", "size", "note", "example", "achieved"}`.
- `images` entries are `{"src", "label"}`. `src` is a URL, or `assets/examples/<file>`. A local file goes in
  `frontend/public/assets/examples/` and needs `npm run build` in `novelty/frontend`.

When you finish a run that beats the previous best, update both the idea and the `achieved` rows in `task.json`.

## Working rules

1. **One node is one idea.** The same method on another model, dataset or run is not a new node: add rows to its
   `experiments` (start each label with the model or run) and update `tested`, `stage`, `scope`, `final`, `code` and
   `results`. A new node is only for a changed method.
2. **Record an idea when it is discussed**, as `idea` / `Planned`, before running it.
3. **Write the success rule before the run**, in `criterion`, and do not change it after seeing results. Record the
   result in `outcome`.
4. **Keep negative results.** Mark them `unp` and explain why in `final`. Do not delete the node.
5. **Report only what was measured.** Say which split a number comes from, and flag choices made after seeing results.
6. Recording an idea is not permission to run it. Ask the user before starting expensive runs.

## The project file (optional)

`data/project.json` names the project and sets the interface's wording, so the same app fits any field. Every key can
be left out; the defaults are shown.

```json
{
  "title": "novelty",
  "description": "",
  "labels": {
    "unit": "samples",
    "sets": "test sets",
    "types": "types",
    "model": "Model",
    "published": "Published",
    "reproduced": "Baseline",
    "best": "Our best",
    "baseline": "Published vs our baseline",
    "input": "Input",
    "output": "Expected output"
  },
  "stages": ["Planned", "Not run", "Cheap test", "Full run", "Done"],
  "glossary": {"ID": "In-domain: test data from the same source as the training data."}
}
```

`glossary` defines the project's terms and abbreviations; they are underlined in the idea text with the definition on
hover. Add a term when you first use it in the data. `stages` are the columns of the overview's pipeline board, in order; an idea whose `stage` is not one of them goes to
an Other column. `unit` is what `tested` and `total` count (questions, images, episodes, proteins). `sets` and `types` name the task
tree's levels. `model`, `published`, `reproduced` and `best` are the columns of the `achieved` rows. When a project
has no published reference, leave those scores `null`.

## Starting a new project

1. Copy `novelty/` without `data/`, `frontend/node_modules/` and `frontend/dist/`.
2. Create `data/project.json`, `data/tasks.json`, and for each task `data/<task>/task.json` and
   `data/<task>/ideas.json`. Start each task with one `base` idea: the baseline everything is compared with.
3. Run `python -m unittest test_api` in `novelty/backend`. All tests read whatever data is in use, so they must pass.
4. Set up and start the app as in [README.md](README.md).

Or keep one copy of the app and point it at another data folder with the `IDEAS_DATA` environment variable.
