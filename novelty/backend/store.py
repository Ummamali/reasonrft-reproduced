"""Read-only access to the idea tracker's JSON files.

Layout of the data directory:
    project.json          optional: project title and the interface's wording (labels)
    literature.json       optional: papers and their impact rings
    tasks.json            ordered list of task ids (the order of the navigation tabs)
    <task>/task.json      the task: title, size of the benchmark, and `about` (examples, test sets, scores)
    <task>/ideas.json     the ideas tried on the task, in drawing order

The files are edited by hand (or by Claude); the web app only reads them. They are read on every request, so an edit
shows up on the next page load without restarting the server.
"""
import json
from pathlib import Path


class NotFound(Exception):
    pass


class Store:
    def __init__(self, root):
        self.root = Path(root)

    def _read(self, path):
        with open(path, encoding="utf-8") as f:
            return json.load(f)

    def project(self):
        path = self.root / "project.json"
        return self._read(path) if path.is_file() else {}

    def literature(self):
        path = self.root / "literature.json"
        return self._read(path) if path.is_file() else []

    def version(self):
        """Changes whenever any data file changes: the newest modification time and the number of files."""
        files = list(self.root.rglob("*.json"))
        return f"{max((f.stat().st_mtime_ns for f in files), default=0)}-{len(files)}"

    def task_ids(self):
        path = self.root / "tasks.json"
        return self._read(path) if path.is_file() else []

    def _dir(self, task_id):
        if task_id not in self.task_ids():
            raise NotFound(f"No task '{task_id}'.")
        return self.root / task_id

    def task(self, task_id):
        return self._read(self._dir(task_id) / "task.json")

    def ideas(self, task_id):
        return self._read(self._dir(task_id) / "ideas.json")

    def idea(self, task_id, idea_id):
        for idea in self.ideas(task_id):
            if idea["id"] == idea_id:
                return idea
        raise NotFound(f"No idea '{idea_id}' in task '{task_id}'.")
