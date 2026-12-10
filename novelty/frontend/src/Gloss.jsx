import { createContext, useContext, useMemo } from "react";

// The project's glossary ({term: definition}), from GET /api/project.
export const Glossary = createContext({});

// Text with every glossary term marked; hovering a term shows its definition.
export function Gloss({ children }) {
  const glossary = useContext(Glossary);
  const re = useMemo(() => {
    const terms = Object.keys(glossary).sort((a, b) => b.length - a.length)  // longest first: DS-M before DS
      .map(t => t.replace(/[.*+?^${}()|[\]\\]/g, "\\$&"));
    return terms.length ? new RegExp(`(?<![\\w-])(${terms.join("|")})(?![\\w-])`, "g") : null;
  }, [glossary]);
  if (!re || typeof children !== "string") return children;
  const out = [];
  let last = 0;
  for (const m of children.matchAll(re)) {
    out.push(children.slice(last, m.index));
    out.push(<abbr key={m.index} className="gloss" title={glossary[m[1]]} tabIndex={0}>{m[1]}</abbr>);
    last = m.index + m[1].length;
  }
  out.push(children.slice(last));
  return out;
}
