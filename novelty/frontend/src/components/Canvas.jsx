import { forwardRef, useEffect, useRef } from "react";
import { LABEL } from "../constants.js";
import { H, W } from "../layout.js";

// The svg: scroll to zoom, drag to pan. The viewBox is set by the Viewport, never by React.
export default function Canvas({ svgRef, vp, focus, hidden, label, role = "img", onBackground, onPanStart, children }) {
  const panStart = useRef(onPanStart);
  panStart.current = onPanStart;
  useEffect(() => {
    const svg = svgRef.current;
    let drag = null;
    const wheel = e => { e.preventDefault(); vp.zoom(e.deltaY < 0 ? 1 / 1.15 : 1.15, ...vp.toSvg(e.clientX, e.clientY)); };
    const down = e => { vp.stop(); drag = { x: e.clientX, y: e.clientY, vx: vp.vb.x, vy: vp.vb.y }; vp.moved = false; };
    const move = e => {
      if (!drag) return;
      const r = svg.getBoundingClientRect(), dx = e.clientX - drag.x, dy = e.clientY - drag.y;
      if (!vp.moved && Math.abs(dx) + Math.abs(dy) > 4) { vp.moved = true; svg.style.cursor = "grabbing"; panStart.current?.(); }
      if (vp.moved) { vp.vb.x = drag.vx - dx / r.width * vp.vb.w; vp.vb.y = drag.vy - dy / r.height * vp.vb.h; vp.apply(); }
    };
    const up = () => { drag = null; svg.style.cursor = ""; setTimeout(() => { vp.moved = false; }, 0); };
    svg.addEventListener("wheel", wheel, { passive: false });
    svg.addEventListener("pointerdown", down);
    addEventListener("pointermove", move);
    addEventListener("pointerup", up);
    return () => {
      svg.removeEventListener("wheel", wheel);
      svg.removeEventListener("pointerdown", down);
      removeEventListener("pointermove", move);
      removeEventListener("pointerup", up);
    };
  }, [svgRef, vp]);

  return (
    <svg ref={svgRef} id="g" role={role} aria-label={label} className={[focus && "focus", hidden && "hidden"].filter(Boolean).join(" ")}
      onClick={e => { if (!vp.moved && !e.target.closest(".node")) onBackground?.(); }}>
      <defs>
        <marker id="ar" viewBox="0 0 10 10" refX={9} refY={5} markerWidth={8} markerHeight={8} orient="auto-start-reverse">
          <path d="M0 0L10 5L0 10z" fill="var(--muted)" />
        </marker>
      </defs>
      {children}
    </svg>
  );
}

// An arrow. With onHover it gets a wide invisible path so the thin line is easy to hover.
export function Edge({ d, on, dim, path, onHover }) {
  return (
    <g className={"edgeg" + (dim ? " dim" : "") + (path ? " path" : "") + (on ? " lin" : "")}
      onMouseEnter={onHover && (e => onHover(e.clientX, e.clientY))}
      onMouseMove={onHover && (e => onHover(e.clientX, e.clientY))}
      onMouseLeave={onHover && (() => onHover(null))}>
      <path className={"edge" + (on ? " on" : "")} d={d} markerEnd="url(#ar)" />
      {onHover && <path className="hit" d={d} />}
    </g>
  );
}

// A node of either view: an idea (n.idea set) or a task tree node (n.meta set).
export const Node = forwardRef(function Node({ n, selected, dim, lineage, onOpen }, ref) {
  const v = n.idea?.verdict ?? "base", best = !!n.idea?.best;
  const meta = n.idea ? `${LABEL[v]} · ${n.idea.date}` : n.meta;
  const two = n.lines.length > 1;
  return (
    <g ref={ref} className={"node" + (selected ? " sel" : "") + (dim ? " dim" : "") + (lineage ? " lin" : "")} tabIndex={0} role="button"
      aria-label={n.idea ? `${n.title}, ${LABEL[v]}` : `${n.title}, ${n.meta}`}
      onClick={() => onOpen(false)}
      onKeyDown={e => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); onOpen(true); } }}>
      {best && <rect className="best-ring" x={n.x - 6} y={n.y - 6} width={W + 12} height={H + 12} rx={14} />}
      <rect x={n.x} y={n.y} width={W} height={H} rx={10} fill={`var(--${v}-bg)`} stroke={`var(--${v})`} />
      {best && (
        <g className="best-tag">
          <rect x={n.x + W - 58} y={n.y - 16} width={56} height={20} rx={10} />
          <text x={n.x + W - 30} y={n.y - 2} textAnchor="middle">★ BEST</text>
        </g>
      )}
      <text className="t" x={n.x + 12} y={n.y + 30}>
        {two ? n.lines.map((line, k) => <tspan key={k} x={n.x + 12} y={n.y + 30 + (k ? 10 : -7)}>{line}</tspan>) : n.title}
      </text>
      <text className="m" x={n.x + 12} y={n.y + (two ? 62 : 52)}>{meta}</text>
    </g>
  );
});
