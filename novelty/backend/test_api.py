"""Tests for the API and for the data files (run after editing them by hand):  python novelty/backend/test_api.py"""
import json
import unittest

from fastapi.testclient import TestClient
from pydantic import ConfigDict

import models
from app import DATA, app

client = TestClient(app, follow_redirects=False)
TASKS = json.loads((DATA / "tasks.json").read_text("utf-8"))
FIRST = TASKS[0]


def strict(model):
    """The same model, but refusing unknown fields, so a typo in a data file fails the test."""
    return type("Strict" + model.__name__, (model,), {"model_config": ConfigDict(extra="forbid")})


class DataFiles(unittest.TestCase):
    def test_files_match_models(self):
        for tid in json.loads((DATA / "tasks.json").read_text("utf-8")):
            task = json.loads((DATA / tid / "task.json").read_text("utf-8"))
            strict(models.Task).model_validate({**task, "id": tid})
            about = task["about"]
            n = len(about["sets"])
            self.assertTrue(len(about["setExamples"]) == len(about["achieved"]) == n, tid)
            self.assertTrue(all(len(s) == 4 for s in about["sets"]), tid)
            self.assertGreater(task["total"], 0, tid)
            for idea in json.loads((DATA / tid / "ideas.json").read_text("utf-8")):
                with self.subTest(task=tid, idea=idea.get("id")):
                    strict(models.Idea).model_validate(idea)
                    self.assertTrue(all(len(e) == 7 for e in idea["experiments"]))

    def test_cli_round_trip(self):
        """cli.py rewrites ideas.json in its own layout: the data must come back unchanged, and rewriting is stable."""
        from cli import dumps_ideas
        for tid in TASKS:
            ideas = json.loads((DATA / tid / "ideas.json").read_text("utf-8"))
            text = dumps_ideas(ideas)
            self.assertEqual(json.loads(text), ideas, tid)
            self.assertEqual(dumps_ideas(json.loads(text)), text, tid)

    def test_project_file(self):
        path = DATA / "project.json"
        if path.is_file():
            project = json.loads(path.read_text("utf-8"))
            strict(models.Project).model_validate(project)
            strict(models.Labels).model_validate(project.get("labels", {}))

    def test_task_ids(self):
        for tid in TASKS:
            self.assertNotIn(tid, {"overview", "literature"}, f"'{tid}' is reserved for a main page")
            self.assertRegex(tid, r"^[A-Za-z0-9_-]+$")

    def test_graph_is_consistent(self):
        for tid in json.loads((DATA / "tasks.json").read_text("utf-8")):
            ideas = json.loads((DATA / tid / "ideas.json").read_text("utf-8"))
            by_id = {i["id"]: i for i in ideas}
            self.assertEqual(len(by_id), len(ideas), f"{tid}: duplicate idea ids")
            for i in ideas:
                for p in i["parents"]:
                    self.assertIn(p, by_id, f"{tid}/{i['id']}: unknown parent {p}")
            state = {}

            def visit(i):
                self.assertNotEqual(state.get(i), 1, f"{tid}: parents form a cycle through {i}")
                if state.get(i) == 2:
                    return
                state[i] = 1
                for p in by_id[i]["parents"]:
                    visit(p)
                state[i] = 2
            for i in by_id:
                visit(i)


class Api(unittest.TestCase):
    """Runs on whatever data folder is in use (IDEAS_DATA), so it makes no assumption about the project."""

    def test_project(self):
        r = client.get("/api/project")
        self.assertEqual(r.status_code, 200)
        self.assertTrue(r.json()["labels"]["unit"])  # defaults fill in anything project.json leaves out

    def test_tasks(self):
        tasks = client.get("/api/tasks").json()
        self.assertEqual([t["id"] for t in tasks], TASKS)
        self.assertEqual(tasks[0]["url"], f"/api/tasks/{FIRST}")

    def test_task_and_ideas(self):
        task = client.get(f"/api/tasks/{FIRST}").json()
        self.assertEqual(task["id"], FIRST)
        ideas = client.get(f"/api/tasks/{FIRST}/ideas").json()
        self.assertEqual(len(ideas), client.get("/api/tasks").json()[0]["ideaCount"])
        if ideas:
            one = client.get(f"/api/tasks/{FIRST}/ideas/{ideas[-1]['id']}").json()
            self.assertEqual(one["parents"], ideas[-1]["parents"])

    def test_all_ideas(self):
        ideas = client.get("/api/ideas").json()
        self.assertEqual(len(ideas), sum(t["ideaCount"] for t in client.get("/api/tasks").json()))
        self.assertTrue(all(i["task"] in TASKS for i in ideas))

    def test_reports(self):
        r = client.get("/api/report.md")
        self.assertEqual(r.status_code, 200)
        self.assertTrue(r.headers["content-type"].startswith("text/markdown"))
        title = client.get(f"/api/tasks/{FIRST}").json()["title"]
        self.assertIn(f"## {title}", r.text)
        r = client.get(f"/api/tasks/{FIRST}/report.md")
        self.assertTrue(r.text.startswith(f"# {title}"))
        self.assertEqual(client.get("/api/tasks/no-such-task/report.md").status_code, 404)

    def test_attention(self):
        import attention
        from datetime import date
        project = client.get("/api/project").json()
        task = {"total": 100, "about": {"achieved": [{"rows": [["m", 1.0, 2.0, None, ""]]}]}}
        idea = lambda **k: {"id": "x", "title": "X", "verdict": "idea", "stage": project["stages"][0], "date": "2027-01-01",
                            "tested": 0, "code": [], "results": [], **k}
        kinds = lambda ideas: {f["kind"] for f in attention.find(project, [("t", task, ideas)], DATA, date(2027, 3, 1))}
        self.assertIn("stale", kinds([idea()]))
        self.assertNotIn("stale", kinds([idea(date="2027-02-25")]))
        self.assertIn("missing-path", kinds([idea(code=["no/such/file.py"])]))
        self.assertNotIn("missing-path", kinds([idea(code=["tasks.json", "*/task.json"])]))
        self.assertIn("summary-behind", kinds([idea(verdict="pro", best=True, tested=5, stage="Done")]))
        self.assertEqual(client.get("/api/attention").status_code, 200)

    def test_version(self):
        v = client.get("/api/version").json()["version"]
        self.assertEqual(client.get("/api/version").json()["version"], v)

    def test_digest(self):
        r = client.get("/api/digest.md?days=3650")
        self.assertEqual(r.status_code, 200)
        self.assertIn("the last 3650 days", r.text)

    def test_not_found(self):
        for url in ("/api/tasks/no-such-task", "/api/tasks/no-such-task/ideas", f"/api/tasks/{FIRST}/ideas/no-such-idea",
                    "/api/nope"):
            r = client.get(url)
            self.assertEqual(r.status_code, 404, url)
            self.assertIn("detail", r.json())

    def test_read_only(self):
        for method in ("post", "put", "patch", "delete"):
            for url in ("/api/project", "/api/literature", "/api/tasks", f"/api/tasks/{FIRST}/ideas"):
                self.assertEqual(getattr(client, method)(url).status_code, 405, f"{method} {url}")

    def test_literature(self):
        response = client.get("/api/literature")
        self.assertEqual(response.status_code, 200)
        path = DATA / "literature.json"
        self.assertEqual(response.json(), json.loads(path.read_text("utf-8")) if path.is_file() else [])

    def test_pages(self):
        r = client.get("/")
        self.assertEqual((r.status_code, r.headers["location"]), (302, "/overview"))
        self.assertIn(client.get("/overview").status_code, (200, 503))
        self.assertIn(client.get("/literature").status_code, (200, 503))
        self.assertIn(client.get("/literature/timeline").status_code, (200, 503))
        r = client.get(f"/{FIRST}.html")
        self.assertEqual((r.status_code, r.headers["location"]), (301, f"/{FIRST}"))
        self.assertIn(client.get(f"/{FIRST}").status_code, (200, 503))  # 503 until the frontend is built
        self.assertEqual(client.get("/no-such-page").status_code, 404)
        self.assertEqual(client.get("/..%2Fbackend%2Fapp.py").status_code, 404)
        self.assertEqual(client.get("/api/openapi.json").status_code, 200)

    def test_built_files_have_the_right_type(self):
        from app import DIST
        js = next((DIST / "assets").glob("*.js"), None) if (DIST / "assets").is_dir() else None
        if js is None:
            self.skipTest("frontend not built")
        self.assertTrue(client.get(f"/assets/{js.name}").headers["content-type"].startswith("text/javascript"))
        png = next((DIST / "assets").rglob("*.png"), None)
        if png:
            path = png.relative_to(DIST).as_posix()
            self.assertEqual(client.get(f"/{path}").headers["content-type"], "image/png")


if __name__ == "__main__":
    unittest.main()
