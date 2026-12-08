import { useState } from "react";
import { LABEL, totalOf } from "../constants.js";
import { useLabels } from "../labels.js";

const ORDER = { base: 0, pro: 1, neu: 2, idea: 3, unp: 4 };
const OUTCOME = { met: "✓ met", "not met": "✗ not met", pending: "… pending" };

// the highest numeric score among an idea's experiments, with its label (none for the baseline, whose rows are analyses)
export const topResult = idea => idea.verdict === "base" ? null : idea.experiments
  .filter(e => typeof e[1] === "number")
  .reduce((best, e) => (!best || e[1] > best[1] ? e : best), null);

// Every idea of the task as a sortable table. Rows the filter hides are left out.
export default function IdeaTable({ ideas, task, matching, selected, onOpen, top }) {
  const L = useLabels();
  const total = totalOf(task);
  const [sort, setSort] = useState({ key: "date", dir: -1 });
  const cols = [
    ["title", "Idea", i => i.title],
    ["verdict", "Verdict", i => ORDER[i.verdict]],
    ["stage", "Stage", i => i.stage],
    ["date", "Date", i => i.date],
    ["tested", "Tested", i => i.tested],
    ["top", "Highest score", i => topResult(i)?.[1] ?? -Infinity],
    ["outcome", "Success rule", i => ({ met: 0, pending: 1, "not met": 2 }[i.outcome] ?? 3)],
  ];
  const by = cols.find(c => c[0] === sort.key)[2];
  const rows = ideas.filter(i => matching.has(i.id)).sort((a, b) => {
    const x = by(a), y = by(b);
    return (x < y ? -1 : x > y ? 1 : 0) * sort.dir;
  });
  const click = key => setSort(s => ({ key, dir: s.key === key ? -s.dir : key === "title" || key === "stage" ? 1 : -1 }));
  return (
    <div className="panel itable" style={{ top }}>
      <table>
        <thead>
          <tr>
            {cols.map(([key, name]) => (
              <th key={key} title={key === "top" ? "The highest score among the idea's experiments; the label below says which one" : undefined} aria-sort={sort.key === key ? (sort.dir > 0 ? "ascending" : "descending") : undefined}>
                <button onClick={() => click(key)}>{name}{sort.key === key ? (sort.dir > 0 ? " ▲" : " ▼") : ""}</button>
              </th>
            ))}
            <th>Next step</th>
          </tr>
        </thead>
        <tbody>
          {rows.map(i => {
            const t = topResult(i);
            return (
              <tr key={i.id} className={selected === i.id ? "sel" : ""} tabIndex={0} onClick={() => onOpen(i.id)}
                onKeyDown={e => { if (e.key === "Enter") onOpen(i.id); }}>
                <td className="name">{i.title}{i.best && <span className="star" title="Best so far"> ★</span>}</td>
                <td><span className={"pill v-" + i.verdict}>{LABEL[i.verdict]}</span></td>
                <td>{i.stage}</td>
                <td className="num">{i.date}</td>
                <td className="num" title={`${i.tested.toLocaleString()} of ${total.toLocaleString()} ${L.unit}`}>
                  <div className="mini"><i style={{ width: Math.min(100, 100 * i.tested / total) + "%", background: `var(--${i.verdict})` }} /></div>
                  {(100 * i.tested / total).toFixed(0)}%
                </td>
                <td className="num" title={t ? t[0] : ""}>{t ? t[1].toFixed(1) : "—"}{t && <small>{t[0]}</small>}</td>
                <td className={"oc " + (i.outcome || "").replace(" ", "-")}>{i.criterion ? OUTCOME[i.outcome || "pending"] : "—"}</td>
                <td className="nxt">{i.next || ""}</td>
              </tr>
            );
          })}
        </tbody>
      </table>
      {!rows.length && <p className="empty">No idea matches the filter.</p>}
    </div>
  );
}
