import { forwardRef } from "react";
import { LEGEND, totalOf } from "../constants.js";
import { useLabels } from "../labels.js";
import Nav from "./Nav.jsx";

// Top-left panel: page tabs, title, view switch, search and filters, legend.
// filter: { q, verdicts (Set; empty = all), tag ("" = all) }; matches: number of ideas passing it.
const Header = forwardRef(function Header({ tasks, task, ideas, view, pressed, onView, onNavigate, filter, onFilter, matches, showPath, onShowPath }, ref) {
  const L = useLabels();
  const tree = view === "tree";
  const present = new Set(ideas.map(n => n.verdict));
  const tags = [...new Set(ideas.flatMap(n => n.tags || []))].sort();
  const toggle = v => {
    const next = new Set(filter.verdicts);
    next.has(v) ? next.delete(v) : next.add(v);
    onFilter({ ...filter, verdicts: next });
  };
  const active = filter.q || filter.verdicts.size || filter.tag;
  return (
    <header className="panel" id="top" ref={ref}>
      <Nav tasks={tasks} current={task.id} onNavigate={onNavigate} />
      <h1>{task.title}: <span>{{ tree: "task tree", table: "idea table" }[view] || "idea graph"}</span></h1>
      <div className="row">
        <div className="views" role="group" aria-label="View">
          <button aria-pressed={pressed === "idea"} onClick={() => onView("idea")}>Idea graph</button>
          <button aria-pressed={pressed === "table"} onClick={() => onView("table")}>Table</button>
          <button aria-pressed={pressed === "tree"} onClick={() => onView("tree")}>Task tree</button>
        </div>
        <a className="btn" href={`/api/tasks/${encodeURIComponent(task.id)}/report.md`} download={`${task.id}-report.md`}
          title="All ideas of this task as a Markdown report">Report ↓</a>
      </div>
      {tree ? (
        <p className="sub">The task, its {L.sets} and their {L.types}. Click a node for its details.</p>
      ) : (
        <>
          <p className="sub">{view === "table" ? "Every idea in one table. Click a column to sort, a row for its details."
            : "Arrow = parent idea to the idea that grew out of it. Click a node for its details, hover an arrow for why. Scroll to zoom, drag to pan."}</p>
          <div className="filters">
            <input type="search" placeholder="Search ideas…" aria-label="Search ideas" value={filter.q}
              onChange={e => onFilter({ ...filter, q: e.target.value })} />
            {tags.length > 0 && (
              <select aria-label="Tag" value={filter.tag} onChange={e => onFilter({ ...filter, tag: e.target.value })}>
                <option value="">All tags</option>
                {tags.map(t => <option key={t}>{t}</option>)}
              </select>
            )}
            {onShowPath && (
              <button className="chipf" aria-pressed={showPath} onClick={() => onShowPath(!showPath)}
                title="Show only the ideas that led to the best one">★ Path to best</button>
            )}
            {active && <span className="count">{matches} of {ideas.length}
              <button className="link" onClick={() => onFilter({ q: "", verdicts: new Set(), tag: "" })}>clear</button></span>}
          </div>
          <div className="bar">
            {LEGEND.filter(([v]) => present.has(v)).map(([v, text]) => (
              <button key={v} className="chipf" aria-pressed={filter.verdicts.has(v)} onClick={() => toggle(v)}
                title="Show only ideas with this verdict (click again to undo)">
                <i style={{ color: `var(--${v})`, background: `var(--${v}-bg)` }} />{text}
              </button>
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

// Does an idea pass the filter? Search looks at the title, summary, verdict text, stage, tags and next step.
export function matchesFilter(idea, filter) {
  if (filter.verdicts.size && !filter.verdicts.has(idea.verdict)) return false;
  if (filter.tag && !(idea.tags || []).includes(filter.tag)) return false;
  const q = filter.q.trim().toLowerCase();
  if (!q) return true;
  const text = [idea.title, idea.summary, idea.final, idea.stage, idea.scope, idea.next, ...(idea.tags || [])].join(" ").toLowerCase();
  return q.split(/\s+/).every(w => text.includes(w));
}
