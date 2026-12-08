import { useLayoutEffect, useRef } from "react";
import { Gloss } from "../Gloss.jsx";

// Tooltip for a hovered arrow: why the child idea followed the parent. Placed beside the pointer, kept on screen.
export default function EdgeTip({ edge, x, y }) {
  const ref = useRef(null);
  useLayoutEffect(() => {
    const tip = ref.current, r = tip.getBoundingClientRect();
    let l = x + 16, t = y + 16;
    if (l + r.width > innerWidth - 8) l = x - r.width - 16;
    if (t + r.height > innerHeight - 8) t = innerHeight - r.height - 8;
    tip.style.left = Math.max(8, l) + "px";
    tip.style.top = Math.max(8, t) + "px";
  }, [x, y]);
  const { from, to } = edge;
  return (
    <div id="tip" role="tooltip" ref={ref} style={{ display: "block" }}>
      <h3>{from.title} → {to.title}</h3>
      {to.idea.edge && <b>{to.idea.edge}</b>}
      <b>Why this idea followed</b>
      <p><Gloss>{to.idea.edgeWhy || "No explanation written yet."}</Gloss></p>
    </div>
  );
}
