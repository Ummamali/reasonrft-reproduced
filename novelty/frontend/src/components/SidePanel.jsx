import { forwardRef, useRef } from "react";
import { IdeaDetails, SetDetails } from "./Details.jsx";

export function DetailPanel({ panelRef, open, wide, label = "Details", onClose, children }) {
  return (
    <aside id="side" ref={panelRef} aria-label={label} inert={!open}
      className={[open && "open", wide && "wide"].filter(Boolean).join(" ")}>
      <button id="sideclose" title="Close (Esc)" aria-label="Close" onClick={onClose}>×</button>
      <div>{children}</div>
    </aside>
  );
}

// Details panel on the right. It keeps showing the last node while it slides out.
const SidePanel = forwardRef(function SidePanel({ sel, task, ideas, onClose }, ref) {
  const last = useRef(null);
  if (sel) last.current = sel;
  const n = last.current;
  const wide = n && !n.idea && n.i < 0;  // the task itself: room for input and output side by side
  return (
    <DetailPanel panelRef={ref} open={Boolean(sel)} wide={wide} onClose={onClose}>
      {n && (n.idea ? <IdeaDetails key={n.key} idea={n.idea} task={task} ideas={ideas} /> : <SetDetails task={task} i={n.i} j={n.j} />)}
    </DetailPanel>
  );
});
export default SidePanel;
