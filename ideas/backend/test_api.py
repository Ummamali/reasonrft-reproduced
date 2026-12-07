"""Tests for the API and for the data files (run after editing them by hand):  python ideas/backend/test_api.py"""
import json
import unittest

from fastapi.testclient import TestClient
from pydantic import ConfigDict

import models
from app import DATA, app

client = TestClient(app, follow_redirects=False)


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
            self.assertTrue(task.get("runs") or task.get("total"), tid)
            for idea in json.loads((DATA / tid / "ideas.json").read_text("utf-8")):
                with self.subTest(task=tid, idea=idea.get("id")):
                    strict(models.Idea).model_validate(idea)
                    self.assertTrue(all(len(e) == 7 for e in idea["experiments"]))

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
    def test_tasks(self):
        r = client.get("/api/tasks")
        self.assertEqual(r.status_code, 200)
        tasks = r.json()
        self.assertEqual([t["id"] for t in tasks], ["spatial_transformation", "visual_counting", "structure_perception"])
        self.assertEqual(tasks[1]["url"], "/api/tasks/visual_counting")
        self.assertGreater(tasks[1]["ideaCount"], 0)

    def test_task_and_ideas(self):
        task = client.get("/api/tasks/visual_counting").json()
        self.assertEqual((task["id"], task["title"]), ("visual_counting", "Visual Counting"))
        self.assertNotIn("total", task)  # unset fields are left out
        ideas = client.get("/api/tasks/visual_counting/ideas").json()
        self.assertEqual(ideas[0]["id"], "base")
        idea = client.get("/api/tasks/visual_counting/ideas/vote").json()
        self.assertEqual(idea["parents"], ["base"])

    def test_not_found(self):
        for url in ("/api/tasks/nope", "/api/tasks/nope/ideas", "/api/tasks/visual_counting/ideas/nope", "/api/nope"):
            r = client.get(url)
            self.assertEqual(r.status_code, 404, url)
            self.assertIn("detail", r.json())

    def test_read_only(self):
        for method in ("post", "put", "patch", "delete"):
            for url in ("/api/tasks", "/api/tasks/visual_counting/ideas", "/api/tasks/visual_counting/ideas/vote"):
                self.assertEqual(getattr(client, method)(url).status_code, 405, f"{method} {url}")

    def test_pages(self):
        r = client.get("/")
        self.assertEqual((r.status_code, r.headers["location"]), (302, "/spatial_transformation"))
        r = client.get("/visual_counting.html")
        self.assertEqual((r.status_code, r.headers["location"]), (301, "/visual_counting"))
        self.assertIn(client.get("/visual_counting").status_code, (200, 503))  # 503 until the frontend is built
        self.assertEqual(client.get("/nope").status_code, 404)
        self.assertEqual(client.get("/..%2Fbackend%2Fapp.py").status_code, 404)
        self.assertEqual(client.get("/api/openapi.json").status_code, 200)

    def test_built_files_have_the_right_type(self):
        from app import DIST
        js = next((DIST / "assets").glob("*.js"), None) if (DIST / "assets").is_dir() else None
        if js is None:
            self.skipTest("frontend not built")
        self.assertTrue(client.get(f"/assets/{js.name}").headers["content-type"].startswith("text/javascript"))
        self.assertEqual(client.get("/assets/examples/1583.png").headers["content-type"], "image/png")


if __name__ == "__main__":
    unittest.main()
