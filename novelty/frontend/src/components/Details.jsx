import { useEffect, useState } from "react";
import { getAttention } from "../api.js";
import { Gloss } from "../Gloss.jsx";
import { LABEL, signed, totalOf } from "../constants.js";
import { useLabels } from "../labels.js";

const num = v => (v == null ? "—" : v.toFixed(1));
const imgSrc = src => (/^(\/|https?:)/.test(src) ? src : "/" + src);

// ---- an idea
export function IdeaDetails({ idea, task, ideas }) {
  const L = useLabels();
  const [other, setOther] = useState(null);  // the idea compared with this one
  if (other) return <Compare a={idea} b={other} task={task} ideas={ideas} onBack={() => setOther(null)} />;
  const v = idea.verdict;
  const modelTotals = Object.entries(task.totalByModel || {});
  const hasModelCounts = Object.keys(idea.testedByModel || {}).length > 0;
  const coverage = modelTotals.length && (hasModelCounts || !idea.tested)
    ? modelTotals.map(([model, total]) => ({ model, total, tested: idea.testedByModel?.[model] ?? 0 }))
    : [{ model: "", total: totalOf(task), tested: idea.tested }];
  const { sets, setTotals } = task.about;
  return (
    <>
      <h3>{idea.title}{" "}
        <span className={"pill v-" + v}>{LABEL[v]}</span>
        {idea.best && <span className="pill best">★ Best so far</span>}
      </h3>
      <div className="meta">
        {idea.date} · {idea.stage}
        {(idea.tags || []).map(t => <span key={t} className="tag">{t}</span>)}
        {ideas?.length > 1 && (
          <select className="cmp" aria-label="Compare with another idea" value=""
            onChange={e => setOther(ideas.find(i => i.id === e.target.value))}>
            <option value="">Compare with…</option>
            {ideas.filter(i => i.id !== idea.id).map(i => <option key={i.id} value={i.id}>{i.title}</option>)}
          </select>
        )}
      </div>
      <IdeaFindings task={task.id} idea={idea.id} />
      {idea.criterion && (
        <div className={"criterion " + (idea.outcome || "pending").replace(" ", "-")}>
          <span>Success rule, fixed in advance</span>
          <p><Gloss>{idea.criterion}</Gloss></p>
          <strong>{{ met: "✓ Met", "not met": "✗ Not met" }[idea.outcome] || "… Pending"}</strong>
        </div>
      )}
      <b>Tested so far</b>
      {coverage.map(({ model, total, tested }) => {
        const setCounts = idea.testedByModelSet?.[model];
        const hasSetCounts = setTotals?.length > 0 && (setCounts || tested === 0);
        const rows = hasSetCounts
          ? sets.map(([label], index) => ({ label, total: setTotals[index], tested: setCounts?.[index] ?? 0 }))
          : [{ label: "", total, tested }];
        return <div key={model} className="coverage-model">
          {model && <strong>{model}</strong>}
          {rows.map(row => <CoverageBar key={row.label} {...row} unit={L.unit} />)}
        </div>;
      })}
      <p><Gloss>{idea.scope}</Gloss></p>
      <b>The idea</b>
      <p><Gloss>{idea.summary}</Gloss></p>
      {v === "base" && <PaperTable about={task.about} />}
      {idea.experiments.length > 0 && <>
        <b>Experiments</b>
        {idea.accuracySummary?.length ? <>
          <ExperimentTable rows={idea.accuracySummary.map(({ run, single, vote, score, signs, p }) =>
            [run, score, vote, "Vote of 8", signs, p, null, single])} />
          <details className="experiment-details">
            <summary>All experiment results</summary>
            <ExperimentTable rows={idea.experiments} />
          </details>
        </> : <ExperimentTable rows={idea.experiments} />}
      </>}
      <b>Final verdict</b>
      <p><Gloss>{idea.final}</Gloss></p>
      {idea.next && <><b>Next step</b><p className="next"><Gloss>{idea.next}</Gloss></p></>}
      {idea.links?.length > 0 && (
        <><b>Links</b><ul>{idea.links.map(l => <li key={l.url}><a href={l.url} target="_blank" rel="noreferrer">{l.label}</a></li>)}</ul></>
      )}
      <PathList heading="Code" paths={idea.code} none="No code written yet." />
      <PathList heading="Saved results" paths={idea.results} none="No results saved in the project." />
    </>
  );
}

function CoverageBar({ label, tested, total, unit }) {
  const share = total ? 100 * tested / total : 0;
  return <>
    <div>{label && label + " · "}{tested.toLocaleString()} of {total.toLocaleString()} {unit} ({share.toFixed(1)}%)</div>
    <div className="pbar" aria-hidden="true">
      <div className="pfill" style={{ width: Math.min(100, Math.max(tested > 0 ? 1 : 0, share)) + "%" }} />
    </div>
  </>;
}

// two ideas side by side
function Compare({ a, b, task, ideas, onBack }) {
  const L = useLabels();
  const total = totalOf(task);
  const title = id => ideas.find(i => i.id === id)?.title ?? id;
  const rows = [
    ["Verdict", i => <span className={"pill v-" + i.verdict}>{LABEL[i.verdict]}{i.best ? " ★" : ""}</span>],
    ["Stage", i => `${i.stage} · ${i.date}`],
    ["Tested", i => `${i.tested.toLocaleString()} of ${total.toLocaleString()} ${L.unit} (${(100 * i.tested / total).toFixed(1)}%)`],
    ["Grew out of", i => i.parents.map(title).join(", ") || "—"],
    ["The idea", i => <Gloss>{i.summary}</Gloss>],
    ["Experiments", i => i.experiments.length ? (
      <ul>{i.experiments.map(([label, score, ref, refName], k) => (
        <li key={k}><Gloss>{label}</Gloss>: <b className="num">{typeof score === "number" ? score.toFixed(1) : score}</b>
          {typeof ref === "number" && <span className="muted"> vs {ref.toFixed(1)} {refName}</span>}</li>))}</ul>) : "—"],
    ["Success rule", i => i.criterion ? <><Gloss>{i.criterion}</Gloss> <b className="num">({i.outcome || "pending"})</b></> : "—"],
    ["Final verdict", i => <Gloss>{i.final}</Gloss>],
    ["Next step", i => i.next ? <Gloss>{i.next}</Gloss> : "—"],
  ];
  return (
    <div className="compare">
      <button type="button" className="btn back" onClick={onBack}>← Back to {a.title}</button>
      <table>
        <thead><tr><th></th><th>{a.title}</th><th>{b.title}</th></tr></thead>
        <tbody>{rows.map(([name, f]) => <tr key={name}><th>{name}</th><td>{f(a)}</td><td>{f(b)}</td></tr>)}</tbody>
      </table>
    </div>
  );
}

// what the checks found about this idea, if anything
function IdeaFindings({ task, idea }) {
  const [list, setList] = useState([]);
  useEffect(() => {
    let live = true;
    getAttention().then(all => { if (live) setList(all.filter(f => f.task === task && f.idea === idea)); }, () => {});
    return () => { live = false; };
  }, [task, idea]);
  if (!list.length) return null;
  return <ul className="findings">{list.map((f, k) => <li key={k} className={f.level}>{f.message}</li>)}</ul>;
}

// the baseline: every row's published score and our own
function PaperTable({ about }) {
  const L = useLabels();
  return (
    <>
      <b>{L.baseline}</b>
      <table className="exp">
        <thead><tr><th>{L.model}</th><th>{L.published}</th><th>{L.reproduced}</th><th>Δ</th></tr></thead>
        <tbody>
          {about.sets.flatMap(([split], i) => about.achieved[i].rows.map(([model, paper, ours], k) => {
            const short = split.match(/\((.+)\)/)?.[1] ?? split;
            return (
              <tr key={`${i}-${k}`}>
                <td>{model.includes(" ") ? model : `${model} ${short}`}</td>
                <td className="r">{num(paper)}</td>
                <td className="r">{num(ours)}</td>
                <td className="r">{paper == null || ours == null ? "—" : signed(+(ours - paper).toFixed(1))}</td>
              </tr>
            );
          }))}
        </tbody>
      </table>
    </>
  );
}

// The optional eighth cell is the single-answer score for an accuracy summary.
function ExperimentTable({ rows }) {
  return (
    <table className="exp experiment-table">
      <thead><tr>
        <th scope="col">Experiment</th>
        <th scope="col">Score</th>
        <th scope="col" title="The comparison used for the change, wins and losses, and p-value">Reference</th>
        <th scope="col" title="Score minus the reference score">Change</th>
        <th scope="col" title="Questions only the experiment got right (+) and questions only the reference got right (−)">+ / −</th>
        <th scope="col" title="Paired sign test against the reference">p-value</th>
      </tr></thead>
      <tbody>
        {rows.map(([label, score, ref, refName, wl, p, delta, single], k) => {
          const both = typeof score === "number" && typeof ref === "number";
          const d = delta != null ? delta : both ? (score - ref >= 0 ? "+" : "−") + Math.abs(score - ref).toFixed(1) : "";
          const tone = /^\+[0-9.]*[1-9]/.test(d) ? "up" : /^[−-]/.test(d) ? "down" : "";
          const suffix = single == null ? "" : "%";
          return (
            <tr key={k}>
              <th scope="row"><Gloss>{label}</Gloss></th>
              <td className={typeof score === "number" ? "r" : "r wrap"}>{typeof score === "number" ? score.toFixed(1) + suffix : score ?? "—"}</td>
              <td className="r muted">
                {typeof ref === "number" ? ref.toFixed(1) + suffix : refName ? "" : "—"}
                {refName && <small>{refName}</small>}
                {single != null && <small>Single answer · {single.toFixed(1)}%</small>}
              </td>
              <td className={"r " + tone}>{d || "—"}</td>
              <td className="r">{wl || "—"}</td>
              <td className="r">{p || "—"}</td>
            </tr>
          );
        })}
      </tbody>
    </table>
  );
}

// paths are relative to the project root
function PathList({ heading, paths, none }) {
  return (
    <>
      <b>{heading}</b>
      {paths.length ? <ul>{paths.map(p => <li key={p}><code>{p}</code></li>)}</ul> : <p>{none}</p>}
    </>
  );
}

// ---- a task tree node: i is the set (-1 for the task itself), j a type within the set
export function SetDetails({ task, i, j }) {
  const about = task.about;
  if (i < 0) return (
    <>
      <h3>{task.title}</h3>
      <p>{about.line}</p>
      {about.examples.map((ex, k) => (
        <div key={k}><b>Example {k + 1}: {ex.title}</b><Case ex={ex} across /></div>
      ))}
    </>
  );
  const [split, dataset, size, note] = about.sets[i];
  const type = j == null ? null : about.groups[i][j];
  return (
    <>
      <h3>{type ? type.name : split}</h3>
      <p>{type ? `${split} · ${dataset} · ${type.size}` : `${dataset} · ${size}`}</p>
      <Case ex={type ? type.example : about.setExamples[i]} />
      <div className="diff"><strong>What's special</strong><p>{type ? type.note : note}</p></div>
      <AchievedTable {...(type ? type.achieved : about.achieved[i])} />
    </>
  );
}

// one example: what goes into the model, and the expected output
function Case({ ex, across }) {
  const L = useLabels();
  return (
    <div className={"case" + (across ? " across" : "")}>
      <div className={"io in" + (ex.images.length === 1 ? " single" : "")}>
        <b>{L.input}</b>
        <div className="pics">
          {ex.images.map(im => (
            <figure key={im.src}><img src={imgSrc(im.src)} alt={im.label} /><figcaption>{im.label}</figcaption></figure>
          ))}
        </div>
        <p className="q">{ex.question}</p>
      </div>
      <div className="arrow" aria-hidden="true">{across ? "→" : "↓"}</div>
      <div className="io out"><b>{L.output}</b><p className="a">{ex.answer}</p></div>
    </div>
  );
}

// row: [model, authors, reproduced, our best, method]
function AchievedTable({ rows, note }) {
  const L = useLabels();
  return (
    <div className="ach">
      <strong>What we achieved so far</strong>
      <table>
        <thead><tr><th>{L.model}</th><th>{L.published}</th><th>{L.reproduced}</th><th>{L.best}</th><th>Δ</th></tr></thead>
        <tbody>
          {rows.map(([model, authors, ours, best, how], k) => {
            const d = best == null ? null : +(best - ours).toFixed(1);  // our best against the reproduced score
            return (
              <tr key={k}>
                <td>{model}</td><td>{num(authors)}</td><td>{num(ours)}</td>
                <td className="best">{num(best)}{how && <small>{how}</small>}</td>
                <td className={d > 0 ? "up" : d < 0 ? "down" : ""}>{d == null ? "—" : signed(d)}</td>
              </tr>
            );
          })}
        </tbody>
      </table>
      {note && <p>{note}</p>}
    </div>
  );
}
