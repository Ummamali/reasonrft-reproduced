import { useEffect, useRef, useState } from "react";
import { getIdeas, getProject, getTask, getTasks } from "./api.js";
import { Labels } from "./labels.js";
import { reducedMotion } from "./constants.js";
import TaskPage from "./components/TaskPage.jsx";

// The address is /<task>; "/" goes to the first task.
const taskFromPath = () => decodeURIComponent(location.pathname.split("/").filter(Boolean)[0] || "");

export default function App() {
  const [project, setProject] = useState(null);
  const [tasks, setTasks] = useState(null);
  const [taskId, setTaskId] = useState(taskFromPath);
  const [page, setPage] = useState(null);  // { task, ideas } of the task being shown
  const [error, setError] = useState(null);

  useEffect(() => { getProject().then(setProject, setError); getTasks().then(setTasks, setError); }, []);
  useEffect(() => {
    const back = () => setTaskId(taskFromPath());
    addEventListener("popstate", back);
    return () => removeEventListener("popstate", back);
  }, []);
  useEffect(() => {
    if (tasks && !taskId && tasks.length) {
      history.replaceState(null, "", "/" + tasks[0].id);
      setTaskId(tasks[0].id);
    }
  }, [tasks, taskId]);
  // Switching task: the current graph fades out while the next task loads, then the next one fades in.
  const shown = useRef(false);  // a task has been on screen, so the next one fades in
  const [leaving, setLeaving] = useState(false);
  useEffect(() => {
    if (!taskId) return;
    let live = true;
    setError(null);
    if (shown.current) setLeaving(true);
    const fade = new Promise(r => setTimeout(r, shown.current && !reducedMotion() ? 200 : 0));
    Promise.all([getTask(taskId), getIdeas(taskId), fade])
      .then(([task, ideas]) => { if (live) { setPage({ task, ideas }); setLeaving(false); } },
        e => { if (live) { setError(e); setLeaving(false); } });
    return () => { live = false; };
  }, [taskId]);
  useEffect(() => { if (page) shown.current = true; }, [page]);

  const navigate = id => {
    if (id === taskId) return;
    history.pushState(null, "", "/" + id);
    setTaskId(id);
  };

  if (error) return (
    <main className="message">
      <h1>Could not load the idea tracker</h1>
      <p>{error.message}.</p>
      <p>Is the backend running? Start it with <code>python ideas/backend/app.py</code>.</p>
      {tasks && <p>Tasks: {tasks.map(t => <a key={t.id} href={"/" + t.id}>{t.title} </a>)}</p>}
    </main>
  );
  // keep the previous task on screen until the next one has arrived
  if (!project || !tasks || !page) return null;
  return <Labels.Provider value={project.labels}><TaskPage key={page.task.id} tasks={tasks} task={page.task} ideas={page.ideas} onNavigate={navigate}
    leaving={leaving} fadeIn={shown.current} projectTitle={project.title} /></Labels.Provider>;
}
