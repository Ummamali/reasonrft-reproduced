import { useEffect, useState } from "react";
import { LABEL } from "../constants.js";

// "Since your last visit": compares the ideas with a snapshot this browser saved on the previous visit.
// Nothing is sent anywhere. The latest snapshot is in localStorage; the one this browser session started from is kept in
// sessionStorage, so reloading the page keeps showing the same changes.
const KEY = "ideas-tracker-snapshot", START = "ideas-tracker-session-start";
const read = (store, key) => { try { return JSON.parse(store.getItem(key)); } catch { return null; } };
const snap = i => ({ title: i.title, verdict: i.verdict, stage: i.stage, tested: i.tested, exp: i.experiments.length, best: !!i.best });

export function diff(before, ideas) {
  const out = [];
  for (const i of ideas) {
    const key = i.task + "/" + i.id, b = before[key];
    if (!b) { out.push({ idea: i, what: "New idea" }); continue; }
    const c = [];
    if (b.verdict !== i.verdict) c.push(`${LABEL[b.verdict]} → ${LABEL[i.verdict]}`);
    if (b.stage !== i.stage) c.push(`${b.stage} → ${i.stage}`);
    if (!b.best && i.best) c.push("now the best");
    if (i.experiments.length > b.exp) c.push(`${i.experiments.length - b.exp} new result${i.experiments.length - b.exp > 1 ? "s" : ""}`);
    else if (i.tested > b.tested) c.push(`tested on ${(i.tested - b.tested).toLocaleString()} more`);
    if (c.length) out.push({ idea: i, what: c.join(", ") });
  }
  const now = new Set(ideas.map(i => i.task + "/" + i.id));
  for (const [key, b] of Object.entries(before)) if (!now.has(key)) out.push({ idea: null, title: b.title, what: "Removed" });
  return out;
}

export default function Changes({ ideas, title, IdeaLink }) {
  const [state] = useState(() => {
    const start = read(sessionStorage, START) ?? read(localStorage, KEY);
    if (start) sessionStorage.setItem(START, JSON.stringify(start));
    return start;
  });
  useEffect(() => {
    localStorage.setItem(KEY, JSON.stringify({ at: new Date().toISOString(),
      ideas: Object.fromEntries(ideas.map(i => [i.task + "/" + i.id, snap(i)])) }));
  }, [ideas]);
  if (!state) return null;
  const changes = diff(state.ideas, ideas);
  const when = new Date(state.at).toLocaleString(undefined, { dateStyle: "medium", timeStyle: "short" });
  return (
    <section id="changes">
      <h2>Since your last visit <span className="small">{when}</span></h2>
      {changes.length ? (
        <ul className="changes">
          {changes.map((c, k) => (
            <li key={k}>{c.idea ? <><IdeaLink idea={c.idea} /> <span className="small">{title(c.idea.task)}</span></> : <s>{c.title}</s>}
              <span className="what">{c.what}</span></li>
          ))}
        </ul>
      ) : <p className="sub">No changes to any idea.</p>}
    </section>
  );
}
