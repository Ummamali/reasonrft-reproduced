import { useEffect, useState } from "react";
import { getAllIdeas, getAttention, getTask } from "../api.js";
import { LABEL, LEGEND, signed, totalOf } from "../constants.js";
import { useLabels } from "../labels.js";
import Nav, { OVERVIEW } from "./Nav.jsx";
import { chain } from "../lineage.js";
import { Gloss } from "../Gloss.jsx";
import Changes from "./Changes.jsx";

const num = v => (v == null ? "—" : v.toFixed(1));
const VERDICTS = LEGEND.map(([v]) => v);

// The whole project on one page: totals, results per task, the pipeline board, next steps and recent activity.
export default function Overview({ project, tasks, onNavigate }) {
  const L = useLabels();
  const [data, setData] = useState(null);  // { ideas, byTask: {id: task} }
  const [error, setError] = useState(null);
  useEffect(() => {
    document.title = `Overview · ${project.title}`;
    Promise.all([getAllIdeas(), Promise.all(tasks.map(t => getTask(t.id))), getAttention()])
      .then(([ideas, full, findings]) => setData({ ideas, findings, byTask: Object.fromEntries(full.map(t => [t.id, t])) }), setError);
  }, [tasks, project.title]);

  // a link to one idea, opened in its task's graph
  const open = (e, idea) => {
    if (e.button !== 0 || e.metaKey || e.ctrlKey || e.shiftKey || e.altKey) return;
    e.preventDefault();
    onNavigate(idea.task, "#idea=" + encodeURIComponent(idea.id));
  };
  const IdeaLink = ({ idea }) => (
    <a href={`/${idea.task}#idea=${encodeURIComponent(idea.id)}`} onClick={e => open(e, idea)}>{idea.title}</a>
  );

  return (
    <div id="overview">
      <header className="ov-head">
        <Nav tasks={tasks} current={OVERVIEW} onNavigate={onNavigate} />
        <div className="row">
          <div>
            <h1>{project.title}</h1>
            {project.description && <p className="sub">{project.description}</p>}
          </div>
          <div className="btns">
            <a className="btn" href="/api/digest.md?days=7" download="digest.md" title="What happened in the last 7 days, for a meeting">Weekly digest ↓</a>
            <a className="btn" href="/api/report.md" download="report.md" title="Every task and idea as one Markdown report">Report ↓</a>
            <button className="btn" onClick={() => print()} title="Print or save as PDF">Print</button>
          </div>
        </div>
      </header>
      <Intro unit={L.unit} />
      {error && <p className="message">Could not load the overview: {error.message}.</p>}
      {data && <Body data={data} tasks={tasks} stages={project.stages} L={L} IdeaLink={IdeaLink} />}
      {data && Object.keys(project.glossary).length > 0 && (
        <section>
          <h2 id="glossary">Glossary</h2>
          <p className="sub">Terms used in this project. In the idea details they are underlined; hover one for its meaning.</p>
          <dl className="glossary">
            {Object.entries(project.glossary).sort(([a], [b]) => a.localeCompare(b, undefined, { sensitivity: "base" }))
              .map(([term, def]) => <div key={term}><dt>{term}</dt><dd>{def}</dd></div>)}
          </dl>
        </section>
      )}
    </div>
  );
}

function Body({ data, tasks, stages, L, IdeaLink }) {
  const { ideas, byTask, findings } = data;
  const title = id => byTask[id]?.title ?? id;
  const work = ideas.filter(i => i.verdict !== "base");
  const count = v => ideas.filter(i => i.verdict === v).length;
  const tested = work.reduce((a, i) => a + i.tested, 0);
  const next = work.filter(i => i.next);
  const recent = [...work].sort((a, b) => b.date.localeCompare(a.date));

  // pipeline columns: the project's stages in order, then anything else
  const columns = [...stages.map(s => [s, work.filter(i => i.stage === s)]),
    ["Other", work.filter(i => !stages.includes(i.stage))]].filter(([s, list]) => s !== "Other" || list.length);

  return (
    <main>
      <section className="stats">
        <Stat n={tasks.length} label="tasks" />
        <Stat n={work.length} label="ideas" />
        {VERDICTS.filter(v => v !== "base").map(v => <Stat key={v} n={count(v)} label={LABEL[v].toLowerCase()} v={v} />)}
        <Stat n={tested.toLocaleString()} label={`${L.unit} tested`} />
        {work.some(i => i.criterion) && (
          <Stat n={`${work.filter(i => i.outcome === "met").length} / ${work.filter(i => i.criterion).length}`}
            label="success rules met" />
        )}
      </section>

      <nav className="toc" aria-label="Sections">
        {[["changes", "Changes"], ["attention", "Needs attention"], ["results", "Results"], ["pipeline", "Pipeline"], ["backlog", "Backlog"],
          ["lessons", "What we learned"], ["next", "Next steps"], ["activity", "Activity"], ["glossary", "Glossary"]]
          .map(([id, label]) => <a key={id} href={"#" + id} onClick={e => { e.preventDefault(); document.getElementById(id)?.scrollIntoView({ behavior: "smooth" }); }}>{label}</a>)}
      </nav>

      <Changes ideas={ideas} title={title} IdeaLink={IdeaLink} />

      <Attention findings={findings} ideas={ideas} title={title} IdeaLink={IdeaLink} />

      <section>
        <h2 id="results">Results by task</h2>
        <p className="sub">For each {L.sets.replace(/s$/, "")}: the {L.published.toLowerCase()} score, our baseline, our best and the idea behind it.
          Δ is our best minus our baseline.</p>
        <div className="cards">
          {tasks.map(t => <TaskCard key={t.id} task={byTask[t.id]} ideas={ideas.filter(i => i.task === t.id)} L={L} IdeaLink={IdeaLink} />)}
        </div>
      </section>

      <section>
        <h2 id="pipeline">Pipeline</h2>
        <p className="sub">Every idea by stage, across all tasks. The bar is how much of its task it has been tested on.</p>
        <div className="board">
          {columns.map(([stage, list]) => (
            <div key={stage} className="col">
              <h3>{stage} <span>{list.length}</span></h3>
              {list.map(i => (
                <div key={i.task + i.id} className={"card v-" + i.verdict + "-edge"}>
                  <IdeaLink idea={i} />{i.best && <span className="star" title="Best so far"> ★</span>}
                  <div className="small">{title(i.task)} · <span className={"pill v-" + i.verdict}>{LABEL[i.verdict]}</span></div>
                  <div className="pbar" title={`${i.tested.toLocaleString()} of ${totalOf(byTask[i.task]).toLocaleString()} ${L.unit}`}>
                    <div className="pfill" style={{ width: Math.min(100, 100 * i.tested / totalOf(byTask[i.task])) + "%", background: `var(--${i.verdict})` }} />
                  </div>
                </div>
              ))}
              {!list.length && <p className="empty">None</p>}
            </div>
          ))}
        </div>
      </section>

      <Backlog ideas={work.filter(i => i.verdict === "idea")} byId={Object.fromEntries(ideas.map(i => [i.task + "/" + i.id, i]))}
        title={title} IdeaLink={IdeaLink} />

      <Lessons ideas={work.filter(i => i.verdict === "unp")} title={title} IdeaLink={IdeaLink} />

      <div className="two">
        <section>
          <h2 id="next">Next steps</h2>
          {next.length ? (
            <ul className="list">
              {next.map(i => <li key={i.task + i.id}><IdeaLink idea={i} /> <span className="small">{title(i.task)}</span><p><Gloss>{i.next}</Gloss></p></li>)}
            </ul>
          ) : <p className="sub">No idea has a next step yet. Add <code>"next"</code> to an idea in its <code>ideas.json</code>.</p>}
        </section>
        <section>
          <h2 id="activity">Activity</h2>
          <p className="sub">Newest first, by each idea's date.</p>
          <table className="activity">
            <tbody>
              {recent.map(i => (
                <tr key={i.task + i.id}>
                  <td className="date">{i.date}</td>
                  <td><IdeaLink idea={i} /><div className="small">{title(i.task)} · {i.stage}</div></td>
                  <td><span className={"pill v-" + i.verdict}>{LABEL[i.verdict]}</span></td>
                </tr>
              ))}
            </tbody>
          </table>
        </section>
      </div>
    </main>
  );
}

// untested ideas, best value for effort first: what to try next
const RANK = { high: 3, medium: 2, low: 1 };
function Backlog({ ideas, byId, title, IdeaLink }) {
  if (!ideas.length) return null;
  const score = i => (RANK[i.impact] || 2) / (RANK[i.effort] || 2);
  const sorted = [...ideas].sort((a, b) => score(b) - score(a) || b.date.localeCompare(a.date));
  return (
    <section>
      <h2 id="backlog">Backlog <span className="small">{ideas.length} untested ideas</span></h2>
      <p className="sub">Ideas not tried yet, highest expected impact for the effort first (when <code>impact</code> and <code>effort</code> are
        given). Each shows why it came up and the rule it will be judged by.</p>
      <div className="lessons">
        {sorted.map(i => (
          <div key={i.task + i.id} className="lesson todo">
            <div><IdeaLink idea={i} /> <span className="small">{title(i.task)} · from {i.parents.map(p => byId[i.task + "/" + p]?.title || p).join(", ")}</span></div>
            {(i.impact || i.effort) && <div className="ie">{i.impact && <span>impact: {i.impact}</span>}{i.effort && <span>effort: {i.effort}</span>}</div>}
            {i.edgeWhy && <p><Gloss>{i.edgeWhy}</Gloss></p>}
            <p className="rule">{i.criterion ? <>Success rule: <Gloss>{i.criterion}</Gloss></> : "No success rule written yet."}</p>
          </div>
        ))}
      </div>
    </section>
  );
}

// negative results and why they failed, so the same dead end is not tried twice
function Lessons({ ideas, title, IdeaLink }) {
  const [open, setOpen] = useState(false);
  if (!ideas.length) return null;
  const sorted = [...ideas].sort((a, b) => b.date.localeCompare(a.date));
  return (
    <section>
      <h2 id="lessons">What we learned <span className="small">{ideas.length} negative results</span></h2>
      <p className="sub">Ideas that did not work, with the verdict written for each. Check here before trying something similar.</p>
      <div className="lessons">
        {(open ? sorted : sorted.slice(0, 4)).map(i => (
          <div key={i.task + i.id} className="lesson">
            <div><IdeaLink idea={i} /> <span className="small">{title(i.task)} · {i.date}</span></div>
            <p><Gloss>{i.final}</Gloss></p>
          </div>
        ))}
      </div>
      {sorted.length > 4 && <button className="link" onClick={() => setOpen(!open)}>{open ? "Show fewer" : `Show all ${sorted.length}`}</button>}
    </section>
  );
}

// warnings first; info items are folded away when there are many
function Attention({ findings, ideas, title, IdeaLink }) {
  const [all, setAll] = useState(false);
  if (!findings.length) return (
    <section><h2 id="attention">Needs attention</h2><p className="sub">Nothing: no stale plans, missing files or outdated summaries.</p></section>
  );
  const sorted = [...findings].sort((a, b) => (a.level === b.level ? 0 : a.level === "warn" ? -1 : 1));
  const shown = all ? sorted : sorted.slice(0, 6);
  const ideaOf = f => ideas.find(i => i.task === f.task && i.id === f.idea);
  return (
    <section>
      <h2 id="attention">Needs attention <span className="badge">{findings.length}</span></h2>
      <p className="sub">Checks run on the data each time the page loads: stale plans, files that no longer exist, results the
        task summary does not show yet.</p>
      <ul className="attention">
        {shown.map((f, k) => {
          const idea = ideaOf(f);
          return (
            <li key={k} className={f.level}>
              <span className="lvl">{f.level === "warn" ? "!" : "i"}</span>
              <span>{idea ? <IdeaLink idea={idea} /> : <b>{title(f.task)}</b>}
                {idea && <span className="small"> · {title(f.task)}</span>}: {f.message}</span>
            </li>
          );
        })}
      </ul>
      {sorted.length > 6 && <button className="link" onClick={() => setAll(!all)}>{all ? "Show fewer" : `Show all ${sorted.length}`}</button>}
    </section>
  );
}

// how to read the dashboard, for a first visit; hidden once dismissed (remembered in this browser)
function Intro({ unit }) {
  const [open, setOpen] = useState(() => localStorage.getItem("ideas-tracker-intro") !== "hidden");
  const toggle = v => { setOpen(v); localStorage.setItem("ideas-tracker-intro", v ? "shown" : "hidden"); };
  if (!open) return <p className="intro-link"><button className="link" onClick={() => toggle(true)}>How to read this dashboard</button></p>;
  return (
    <aside className="intro">
      <button className="link close" onClick={() => toggle(false)}>Hide</button>
      <b>How to read this dashboard</b>
      <ul>
        <li>The project is split into <b>tasks</b> (the tabs). Each task has a <b>baseline</b> and the <b>ideas</b> tried to beat it.</li>
        <li>An idea's colour is its <b>verdict</b>: <span className="pill v-pro">Promising</span> <span className="pill v-neu">Neutral</span>{" "}
          <span className="pill v-unp">Unpromising</span> <span className="pill v-idea">Untested</span>. ★ marks the best so far.</li>
        <li>An idea moves through <b>stages</b> (the pipeline): from a plan, to a cheap test, to a full run on all {unit}.</li>
        <li>A <b>success rule</b> is written before the run; afterwards it is marked met or not met, so results cannot move the goalposts.</li>
        <li>In a task, the <b>idea graph</b> shows what grew out of what (hover an arrow for why), the <b>table</b> lists every idea,
          and the <b>task tree</b> shows the data and example questions. Press <kbd>?</kbd> there for shortcuts.</li>
        <li>Underlined terms have a definition on hover; all of them are in the <b>glossary</b> at the bottom.</li>
      </ul>
    </aside>
  );
}

function Stat({ n, label, v }) {
  return <div className="stat" style={v ? { borderTopColor: `var(--${v})` } : undefined}><b>{n}</b>{label}</div>;
}

// how the project got to the best idea: each step with the reason on its arrow
function Story({ steps, IdeaLink }) {
  if (steps.length < 2) return null;
  return (
    <ol className="story" aria-label="Path to the best idea">
      {steps.map((s, k) => (
        <li key={s.id}>
          {k > 0 && <span className="why" title={s.edgeWhy || ""}>{s.edge || "led to"} →</span>}
          <span className={"step v-" + s.verdict}><IdeaLink idea={s} /></span>
        </li>
      ))}
    </ol>
  );
}

// one task: its best idea, and a row per set and model with the published, baseline and best scores
function TaskCard({ task, ideas, L, IdeaLink }) {
  const best = ideas.find(i => i.best);
  const about = task.about;
  const rows = about.sets.flatMap(([split], i) => about.achieved[i].rows.map(r => [split, ...r]));
  return (
    <div className="tcard">
      <h3>{task.title}</h3>
      <p className="small">{ideas.length} ideas · best so far: {best ? <IdeaLink idea={best} /> : "none marked"}</p>
      {best && <Story steps={chain(ideas, best.id)} IdeaLink={IdeaLink} />}
      <table>
        <thead><tr><th></th><th>{L.model}</th><th>{L.published}</th><th>{L.reproduced}</th><th>{L.best}</th><th>Δ</th></tr></thead>
        <tbody>
          {rows.map(([split, model, pub, ours, top, how], k) => {
            const d = top == null || ours == null ? null : +(top - ours).toFixed(1);
            return (
              <tr key={k}>
                <td className="split">{split}</td><td>{model}</td><td>{num(pub)}</td><td>{num(ours)}</td>
                <td title={how || undefined}>{num(top)}</td>
                <td className={d > 0 ? "up" : d < 0 ? "down" : ""}>{d == null ? "—" : signed(d)}</td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}
