import { forwardRef } from "react";
import { LEGEND, totalOf } from "../constants.js";
import { useLabels } from "../labels.js";

// Top-left panel: task tabs, title, view switch, help line and legend.
const Header = forwardRef(function Header({ tasks, task, ideas, view, pressed, onView, onNavigate }, ref) {
  const L = useLabels();
  const tree = view === "tree";
  const present = new Set(ideas.map(n => n.verdict));
  const go = (e, id) => {
    if (e.button !== 0 || e.metaKey || e.ctrlKey || e.shiftKey || e.altKey) return;  // let the browser open a new tab
    e.preventDefault();
    onNavigate(id);
  };
  return (
    <header className="panel" id="top" ref={ref}>
      <nav aria-label="Tasks">
        {tasks.map(t => (
          <a key={t.id} href={"/" + t.id} aria-current={t.id === task.id ? "page" : undefined} onClick={e => go(e, t.id)}>{t.title}</a>
        ))}
      </nav>
      <h1>{task.title}: <span>{tree ? "task tree" : "idea graph"}</span></h1>
      <div className="views" role="group" aria-label="View">
        <button aria-pressed={pressed === "idea"} onClick={() => onView("idea")}>Idea graph</button>
        <button aria-pressed={pressed === "tree"} onClick={() => onView("tree")}>Task tree</button>
      </div>
      {tree ? (
        <p className="sub">The task, its {L.sets} and their {L.types}. Click a node for its details.</p>
      ) : (
        <>
          <p className="sub">Arrow = parent idea to the idea that grew out of it. Click a node for its details, hover an arrow for
            why. Scroll to zoom, drag to pan.</p>
          <div className="bar">
            {LEGEND.filter(([v]) => present.has(v)).map(([v, text]) => (
              <span key={v}><i style={{ color: `var(--${v})`, background: `var(--${v}-bg)` }} />{text}</span>
            ))}
            {ideas.some(n => n.best) && (
              <span><i style={{ color: "var(--best)", background: "transparent", borderStyle: "dashed" }} />★ Best so far</span>
            )}
            <span>The bar in a node's details shows how much of the task
              ({task.size || totalOf(task).toLocaleString() + " " + L.unit}) it has been tested on.</span>
          </div>
        </>
      )}
    </header>
  );
});
export default Header;
