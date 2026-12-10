import { useEffect, useRef, useState } from "react";
import { getIdeas, getProject, getTask, getTasks } from "./api.js";
import { Labels } from "./labels.js";
import { Glossary } from "./Gloss.jsx";
import Updates from "./components/Updates.jsx";
import { reducedMotion } from "./constants.js";
import TaskPage from "./components/TaskPage.jsx";
import Overview from "./components/Overview.jsx";
import Literature from "./components/Literature.jsx";
import { LITERATURE, MainNav, OVERVIEW, TIMELINE } from "./components/Nav.jsx";

// The address is /overview, /literature or /<task>; "/" goes to the overview.
const taskFromPath = () => {
  const path = location.pathname.split("/").filter(Boolean).join("/");
  return path === TIMELINE ? TIMELINE : decodeURIComponent(path.split("/")[0] || "");
};
const isLiterature = id => id === LITERATURE || id === TIMELINE;

export default function App() {
  const [project, setProject] = useState(null);
  const [tasks, setTasks] = useState(null);
  const [taskId, setTaskId] = useState(taskFromPath);
  const [page, setPage] = useState(null);  // { task, ideas } of the task being shown
  const [error, setError] = useState(null);
  const [graphReset, setGraphReset] = useState(0);

  useEffect(() => { getProject().then(setProject, setError); getTasks().then(setTasks, setError); }, []);
  useEffect(() => {
    const back = () => {
      const id = taskFromPath();
      setTaskId(id);
      setError(null);
    };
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
    if (!taskId || taskId === OVERVIEW || isLiterature(taskId)) {
      setLeaving(false);
      return;
    }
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
    setError(null);
    if ((taskId === OVERVIEW || isLiterature(taskId)) && id !== OVERVIEW && !isLiterature(id) && page?.task.id !== id) setPage(null);
    history.pushState(null, "", "/" + id + hash);
    setTaskId(id);
  };

  const openGraph = id => {
    if (id !== taskId) {
      navigate(id);
    } else if (location.hash) {
      history.replaceState(null, "", location.pathname + location.search);
      setGraphReset(count => count + 1);
    }
  };

  const isOverview = !taskId || taskId === OVERVIEW;
  const section = isOverview ? OVERVIEW : isLiterature(taskId) ? LITERATURE : "tasks";
  const graphTask = tasks?.find(task => task.id === taskId)?.id ?? page?.task.id ?? tasks?.[0]?.id;
  return (
    <>
      <MainNav taskId={graphTask} current={section} onNavigate={navigate} onTasks={openGraph} />
      {error ? (
        <main className="message">
          <h1>Could not load novelty</h1>
          <p>{error.message}.</p>
          <p>Is the backend running? Start it with <code>python novelty/backend/app.py</code>.</p>
        </main>
      ) : project && tasks && (
        <Labels.Provider value={project.labels}>
          <Glossary.Provider value={project.glossary}>
            {isOverview ? (
              <Overview project={project} tasks={tasks} onNavigate={navigate} />
            ) : section === LITERATURE ? (
              <Literature projectTitle={project.title} current={taskId} onNavigate={navigate} />
            ) : page && (
              <TaskPage key={`${page.task.id}:${page.load}:${graphReset}`} tasks={tasks}
                task={page.task} ideas={page.ideas} onNavigate={navigate} leaving={leaving}
                fadeIn={shown.current} projectTitle={project.title} />
            )}
            <Updates />
          </Glossary.Provider>
        </Labels.Provider>
      )}
    </>
  );
}
