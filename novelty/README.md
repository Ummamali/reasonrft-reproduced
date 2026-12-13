# novelty

A read-only web app for any research project: an overview page (results, pipeline board, next steps, activity) and, for each task, an idea graph (what grew out of what, verdicts,
experiments) and a task tree (sets, their types, examples, scores). Python (FastAPI) REST backend, React (Vite) frontend.
The project's local data is in `data/` (or the folder named by the `IDEAS_DATA` environment variable). Git ignores the JSON records, example images, and paper previews. A fresh checkout opens with an empty dashboard. To see existing experiments, restore your local data and copy any example images and paper previews back before building the frontend.

Literature displays the first page of each paper listed in `data/literature.json`. Set its `classification` to `core`, `related`, or `background` to determine its size and position. Store first-page previews in `frontend/public/assets/papers/` and rebuild the frontend when adding a preview.
Set `first_published` to the first public version's release date in `YYYY-MM-DD` format to place a paper on the Literature timeline.
Set `venue` to the conference or journal that accepted the paper, or to `arXiv` for an arXiv-only preprint.

AI agents: read [AGENTS.md](AGENTS.md) for how to record tasks, ideas and results.

## Setup (once)

```
pip install -r novelty/backend/requirements.txt
cd novelty/frontend
npm install
npm run build
```

## Run

```
python novelty/backend/app.py         # open http://127.0.0.1:8000   (API docs: http://127.0.0.1:8000/api/docs)
```

The backend serves both the API and the built frontend (`frontend/dist`). Run `npm run build` again after changing
the frontend code. Data changes need no rebuild or restart: reload the page.

While working on the frontend, run the backend as above and `npm run dev` in `novelty/frontend`, then open
http://localhost:5173 (changes show at once; `/api` is passed to the backend).

## Layout

```
backend/app.py          FastAPI app: the REST API and the built frontend
backend/models.py       response models (the shape of every resource)
backend/store.py        reads the JSON files
backend/report.py       the Markdown reports
backend/attention.py    the needs-attention checks
backend/cli.py          command line for changing ideas safely (see AGENTS.md)
backend/test_api.py     tests for the API and the data files: python novelty/backend/test_api.py
frontend/src/           React app: App.jsx (routing, loading), components/, layout.js (node positions),
                        viewport.js (zoom and pan), styles.css
frontend/public/assets/examples/   images used in the task tree
data/project.json       optional: project title and the interface's wording
data/tasks.json         task ids, in tab order
data/<task>/task.json   the task: title, total, about (examples, test sets, scores, question types)
data/<task>/ideas.json  the ideas, in drawing order
```

## API

Read-only: every endpoint is GET (other methods get 405).

| Path | Returns |
|---|---|
| `/api/project` | project title and interface wording (defaults filled in) |
| `/api/attention` | what needs attention: stale plans, missing paths, outdated summaries |
| `/api/digest.md?days=7` | the last days as Markdown, for a meeting |
| `/api/version` | changes whenever a data file changes |
| `/api/ideas` | every idea of every task, each with its `task` |
| `/api/report.md` | the whole project as a Markdown report |
| `/api/tasks/{task}/report.md` | one task as a Markdown report |
| `/api/tasks` | tasks in tab order: `[{id, title, ideaCount, url}]` |
| `/api/tasks/{task}` | the task (`task.json`) |
| `/api/tasks/{task}/ideas` | the task's ideas (`ideas.json`) |
| `/api/tasks/{task}/ideas/{idea}` | one idea |

## Changing the data

One node is one idea, for every model and run under study. Running an idea on another model or run (e.g. 7B after
2B) is not a new idea: add its rows to the idea's experiments (labels start with the model or run, e.g. "7B DS-L, 1000 q"),
and update `tested`, `scope`, `final`, `code` and `results`. A new node is only for a changed method.

Edit the local JSON files. To start a tracker from scratch, create `data/tasks.json` with an empty array. An idea has `id, title, verdict (pro|neu|unp|idea|base), parents, date, tested, stage, scope,
summary, experiments, final, code, results` and optionally `best, edge, edgeWhy`. Each experiment is
`[label, score, reference score, reference name, wins-losses, p, delta or null]`. Then run
`python novelty/backend/test_api.py` with at least one local task: it checks every file against the models, and that parents exist and form no cycle.

To add a task, add its id to `data/tasks.json` and create `data/<id>/task.json` and `data/<id>/ideas.json` (copy an
existing task).
