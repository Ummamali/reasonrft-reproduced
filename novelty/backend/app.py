"""novelty backend: a read-only REST API over ../data, and the built React frontend (../frontend/dist).

Run:   python novelty/backend/app.py            then open http://127.0.0.1:8000   (API docs: /api/docs)
Every endpoint is GET; nothing can be changed through the web app. The data folder is ../data, or IDEAS_DATA.

    GET /api/project                     project title and the interface's wording
    GET /api/literature                  papers and their impact rings
    GET /api/tasks                       tasks in tab order
    GET /api/tasks/{task}                one task: title, size, about (examples, sets, scores)
    GET /api/tasks/{task}/ideas          the task's ideas, in drawing order
    GET /api/tasks/{task}/ideas/{idea}   one idea
    GET /api/version                     changes whenever a data file changes
    GET /api/ideas                       every idea of every task, each with its task id
    GET /api/attention                   what needs attention: stale plans, missing paths, outdated summaries
    GET /api/digest.md?days=7            what happened in the last days, for a meeting
    GET /api/report.md                   the whole project as a Markdown report
    GET /api/tasks/{task}/report.md      one task as a Markdown report
"""
import argparse
import mimetypes
import os
from pathlib import Path

from fastapi import APIRouter, FastAPI, HTTPException
from fastapi.responses import FileResponse, PlainTextResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles

from models import Error, Finding, Idea, IdeaInTask, Paper, Project, Task, TaskSummary
from report import digest, project_report, task_report
import attention
from store import NotFound, Store

HERE = Path(__file__).resolve().parent
DATA = Path(os.environ.get("IDEAS_DATA", HERE.parent / "data"))
DIST = Path(os.environ.get("IDEAS_DIST", HERE.parent / "frontend" / "dist"))
# the research project's folder: code and results paths in the data are relative to it
ROOT = Path(os.environ.get("IDEAS_ROOT", HERE.parent.parent))
store = Store(DATA)
# The Windows registry can map .js to text/plain, and browsers refuse to run a module script served as that.
for ext, kind in ((".js", "text/javascript"), (".css", "text/css"), (".svg", "image/svg+xml"), (".png", "image/png"),
                  (".jpg", "image/jpeg")):
    mimetypes.add_type(kind, ext)


def found(fn, *args):
    try:
        return fn(*args)
    except NotFound as e:
        raise HTTPException(404, str(e))


api = APIRouter(prefix="/api", tags=["ideas"], responses={404: {"model": Error}})


@api.get("/project", response_model=Project, summary="Get the project title and interface wording")
def get_project():
    return Project.model_validate(store.project())


@api.get("/literature", response_model=list[Paper], response_model_exclude_none=True,
         summary="List the project's research papers")
def list_literature():
    return store.literature()


def project_dict():
    return get_project().model_dump()


@api.get("/version", summary="A value that changes whenever the data changes (polled by the page)")
def get_version():
    return {"version": store.version()}


@api.get("/ideas", response_model=list[IdeaInTask], response_model_exclude_none=True,
         summary="List every idea of every task")
def list_all_ideas():
    return [{**i, "task": t} for t in store.task_ids() for i in store.ideas(t)]


@api.get("/attention", response_model=list[Finding], summary="What needs attention")
def get_attention():
    tasks = [(t, store.task(t), store.ideas(t)) for t in store.task_ids()]
    return attention.find(project_dict(), tasks, ROOT)


MD = {"content": {"text/markdown": {}}, "description": "A Markdown report"}


@api.get("/report.md", response_class=PlainTextResponse, responses={200: MD}, summary="The whole project as Markdown")
def get_project_report():
    tasks = [(t, store.task(t), store.ideas(t)) for t in store.task_ids()]
    return PlainTextResponse(project_report(project_dict(), tasks), media_type="text/markdown; charset=utf-8")


@api.get("/digest.md", response_class=PlainTextResponse, responses={200: MD},
         summary="What happened in the last days, as Markdown (for a meeting)")
def get_digest(days: int = 7):
    from datetime import date
    tasks = [(t, store.task(t), store.ideas(t)) for t in store.task_ids()]
    return PlainTextResponse(digest(project_dict(), tasks, max(1, days), date.today()), media_type="text/markdown; charset=utf-8")


@api.get("/tasks/{task_id}/report.md", response_class=PlainTextResponse, responses={200: MD},
         summary="One task as Markdown")
def get_task_report(task_id: str):
    task, ideas = found(store.task, task_id), store.ideas(task_id)
    return PlainTextResponse(task_report(task_id, task, ideas, project_dict()), media_type="text/markdown; charset=utf-8")


@api.get("/tasks", response_model=list[TaskSummary], summary="List the tasks")
def list_tasks():
    return [{"id": t, "title": store.task(t)["title"], "ideaCount": len(store.ideas(t)), "url": f"/api/tasks/{t}"}
            for t in store.task_ids()]


@api.get("/tasks/{task_id}", response_model=Task, response_model_exclude_none=True, summary="Get a task")
def get_task(task_id: str):
    return {**found(store.task, task_id), "id": task_id}


@api.get("/tasks/{task_id}/ideas", response_model=list[Idea], response_model_exclude_none=True,
         summary="List a task's ideas")
def list_ideas(task_id: str):
    return found(store.ideas, task_id)


@api.get("/tasks/{task_id}/ideas/{idea_id}", response_model=Idea, response_model_exclude_none=True,
         summary="Get one idea")
def get_idea(task_id: str, idea_id: str):
    return found(store.idea, task_id, idea_id)


app = FastAPI(title="novelty", version="2.0", description="Read-only API over a research project's tasks, ideas and results.",
              docs_url="/api/docs", redoc_url=None, openapi_url="/api/openapi.json")
app.include_router(api)


# ---- the built frontend. Every task page is the same index.html; React reads the task from the address.
@app.get("/api/{rest:path}", include_in_schema=False)
def unknown_api(rest: str):
    raise HTTPException(404, f"No API route /api/{rest}.")


if (DIST / "assets").is_dir():
    app.mount("/assets", StaticFiles(directory=DIST / "assets"), name="assets")


def index():
    if not (DIST / "index.html").is_file():
        return PlainTextResponse("The frontend is not built. Run: cd novelty/frontend && npm install && npm run build",
                                 status_code=503)
    return FileResponse(DIST / "index.html", headers={"Cache-Control": "no-cache"})


OVERVIEW = "overview"  # address of the overview page; a task cannot use this id


@app.get("/", include_in_schema=False)
def home():
    return RedirectResponse("/" + OVERVIEW, status_code=302)


@app.get("/{page}", include_in_schema=False)
def page(page: str):
    tasks = store.task_ids()
    if page.endswith(".html") and page[:-5] in tasks:  # addresses of the old static pages
        return RedirectResponse("/" + page[:-5], status_code=301)
    if page in tasks or page in {OVERVIEW, "literature"}:
        return index()
    file = (DIST / page).resolve()  # top-level files of the build, e.g. favicon.svg
    if file.parent == DIST.resolve() and file.is_file():
        return FileResponse(file)
    raise HTTPException(404, "Not found")


@app.get("/literature/timeline", include_in_schema=False)
def literature_timeline():
    return index()


if __name__ == "__main__":
    import uvicorn

    ap = argparse.ArgumentParser(description="novelty: read-only REST API and the React frontend.")
    ap.add_argument("--host", default="127.0.0.1", help="address to listen on (default: this computer only)")
    ap.add_argument("--port", type=int, default=8000)
    ap.add_argument("--reload", action="store_true", help="restart when the backend code changes")
    args = ap.parse_args()
    os.chdir(HERE)  # so "app:app" imports from here
    print(f"novelty on http://{args.host}:{args.port}  (API docs: /api/docs)  Ctrl+C to stop")
    uvicorn.run("app:app", host=args.host, port=args.port, reload=args.reload)
