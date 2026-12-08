import { useEffect, useRef, useState } from "react";
import { getIdeas, getProject, getTask, getTasks } from "./api.js";
import { Labels } from "./labels.js";
import { Glossary } from "./Gloss.jsx";
import Updates from "./components/Updates.jsx";
import { reducedMotion } from "./constants.js";
import TaskPage from "./components/TaskPage.jsx";
import Overview from "./components/Overview.jsx";
import { OVERVIEW } from "./components/Nav.jsx";

// The address is /overview or /<task>; "/" goes to the overview.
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
    if (tasks && !taskId) {
      history.replaceState(null, "", "/" + OVERVIEW);
      setTaskId(OVERVIEW);
    }
  }, [tasks, taskId]);
  // Switching task: the current graph fades out while the next task loads, then the next one fades in.
  const shown = useRef(false);  // a task has been on screen, so the next one fades in
  const [leaving, setLeaving] = useState(false);
  useEffect(() => {
    if (!taskId || taskId === OVERVIEW) return;
    let live = true;
    setError(null);
    if (shown.current) setLeaving(true);
    const fade = new Promise(r => setTimeout(r, shown.current && !reducedMotion() ? 200 : 0));
    Promise.all([getTask(taskId), getIdeas(taskId), fade])
      .then(([task, ideas]) => { if (live) { setPage({ task, ideas, load: Date.now() }); setLeaving(false); } },
        e => { if (live) { setError(e); setLeaving(false); } });
    return () => { live = false; };
  }, [taskId]);
  useEffect(() => { if (page) shown.current = true; }, [page]);

  // hash: e.g. "#idea=vote" to open one idea of the task
  const navigate = (id, hash = "") => {
    if (id === taskId) return;
    history.pushState(null, "", "/" + id + hash);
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
  if (!project || !tasks) return null;
  if (taskId === OVERVIEW) return <Labels.Provider value={project.labels}><Glossary.Provider value={project.glossary}>
    <Overview project={project} tasks={tasks} onNavigate={navigate} /><Updates /></Glossary.Provider></Labels.Provider>;
  if (!page) return null;
  return <Labels.Provider value={project.labels}><Glossary.Provider value={project.glossary}><TaskPage key={page.task.id + page.load} tasks={tasks} task={page.task} ideas={page.ideas} onNavigate={navigate}
    leaving={leaving} fadeIn={shown.current} projectTitle={project.title} /><Updates /></Glossary.Provider></Labels.Provider>;
}
