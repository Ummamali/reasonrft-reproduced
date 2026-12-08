import { useEffect, useLayoutEffect, useMemo, useRef, useState } from "react";
import { reducedMotion } from "../constants.js";
import { ideaLayout, treeLayout } from "../layout.js";
import { Viewport } from "../viewport.js";
import Canvas, { Edge, Node } from "./Canvas.jsx";
import EdgeTip from "./EdgeTip.jsx";
import Header, { matchesFilter } from "./Header.jsx";
import { ancestors } from "../lineage.js";
import SidePanel from "./SidePanel.jsx";
import IdeaTable from "./IdeaTable.jsx";
import { useLabels } from "../labels.js";

// One task: the idea graph or the task tree on a zoomable canvas, a header, and a details panel.
// leaving: another task is loading, so fade out (and close the details); fadeIn: start hidden and fade in.
export default function TaskPage({ tasks, task, ideas, onNavigate, leaving, fadeIn, projectTitle }) {
  const L = useLabels();
  const [entering, setEntering] = useState(fadeIn);
  useEffect(() => {
    if (!entering) return;
    // two frames: the hidden state is painted first, so the opacity transition runs
    let id = requestAnimationFrame(() => { id = requestAnimationFrame(() => setEntering(false)); });
    return () => cancelAnimationFrame(id);
  }, [entering]);
  // the address: #tree for the task tree, #idea=<id> for one open idea
  const linked = useRef(location.hash.match(/^#idea=(.+)$/)?.[1]);
  const [view, setView] = useState(() => ({ "#tree": "tree", "#table": "table" }[location.hash] || "idea"));  // the view drawn
  const [filter, setFilter] = useState({ q: "", verdicts: new Set(), tag: "" });
  const [showPath, setShowPath] = useState(false);
  const [help, setHelp] = useState(false);
  const [tableTop, setTableTop] = useState(200);  // the table starts below the header panel  // the list of keyboard shortcuts  // highlight the ideas that led to the best one
  const [pressed, setPressed] = useState(view);  // the view chosen (ahead of `view` while fading)
  const [hidden, setHidden] = useState(false);
  const [sel, setSel] = useState(null);  // selected node of the current layout
  const [tip, setTip] = useState(null);  // hovered arrow: { edge, x, y }
  const [zoomPct, setZoomPct] = useState(100);
  const svgRef = useRef(null), topRef = useRef(null), sideRef = useRef(null), nodeEls = useRef({});
  const vp = useRef(null);
  vp.current ??= new Viewport(setZoomPct);

  const ideaView = useMemo(() => ideaLayout(ideas), [ideas]);
  const treeView = useMemo(() => treeLayout(task, L.sets), [task, L.sets]);
  const layout = view === "tree" ? treeView : ideaView;

  useEffect(() => { document.title = `${task.title} · ${projectTitle}`; }, [task.title, projectTitle]);
  const bestId = ideas.find(i => i.best)?.id;
  const onPath = useMemo(() => (showPath && bestId ? ancestors(ideas, bestId) : null), [ideas, bestId, showPath]);
  const matching = useMemo(() => new Set(ideas.filter(i => matchesFilter(i, filter) && (!onPath || onPath.has(i.id))).map(i => i.id)),
    [ideas, filter, onPath]);
  // with an idea open, its ancestry stays visible and its arrows are drawn strong
  const lineage = useMemo(() => (sel?.idea ? ancestors(ideas, sel.key) : new Set()), [ideas, sel]);

  // open the idea named in the address once, then keep the address in step with what is shown
  useEffect(() => {
    if (!linked.current) return;
    const n = ideaView.nodes.find(x => x.key === decodeURIComponent(linked.current));
    linked.current = null;
    if (n) setSel(n);
  }, [ideaView]);
  useEffect(() => {
    if (linked.current) return;
    const hash = view === "tree" ? "#tree" : sel?.idea ? "#idea=" + encodeURIComponent(sel.key) : view === "table" ? "#table" : "";
    history.replaceState(null, "", location.pathname + location.search + hash);
  }, [view, sel]);

  // fit the view whenever it changes (also once the header has its final height) and on resize
  useLayoutEffect(() => {
    vp.current.attach(svgRef.current, topRef.current);
    vp.current.size = layout.size;
    vp.current.fit();
  }, [layout]);
  useLayoutEffect(() => {
    const el = topRef.current;
    if (!el) return;
    const ro = new ResizeObserver(() => setTableTop(el.offsetTop + el.offsetHeight + 12));
    ro.observe(el);
    return () => ro.disconnect();
  }, []);
  useEffect(() => {
    const fit = () => vp.current.fit();
    addEventListener("resize", fit);
    return () => removeEventListener("resize", fit);
  }, []);

  // opening a node glides to it; closing glides back to the whole view
  const wasOpen = useRef(false);
  useEffect(() => {
    if (sel) {
      sideRef.current.scrollTop = 0;
      vp.current.centerOn(sel, sideRef.current.offsetWidth);
      wasOpen.current = true;
    } else if (wasOpen.current) {
      vp.current.glide(vp.current.fitted());
      wasOpen.current = false;
    }
  }, [sel]);

  const close = () => {
    if (!sel) return;
    nodeEls.current[sel.key]?.focus({ preventScroll: true });
    setSel(null);
  };
  useEffect(() => {
    const keys = e => {
      if (e.key === "Escape") { if (help) setHelp(false); else close(); return; }
      if (e.ctrlKey || e.metaKey || e.altKey || e.target.closest?.("input, select, textarea")) return;
      const act = {
        "/": () => document.querySelector("#top input[type=search]")?.focus(),
        "?": () => setHelp(h => !h),
        t: () => switchTo(view === "tree" ? "idea" : "tree"),
        l: () => switchTo(view === "table" ? "idea" : "table"),
        f: () => vp.current.fit(),
        b: () => bestId && view === "idea" && setShowPath(p => !p),
        o: () => onNavigate("overview"),
      }[e.key];
      if (act) { e.preventDefault(); act(); }
    };
    addEventListener("keydown", keys);
    return () => removeEventListener("keydown", keys);
  });

  // switching view fades the canvas out, swaps the view, then fades it back in
  const swap = useRef(0);
  const switchTo = next => {
    setPressed(next);
    clearTimeout(swap.current);
    setHidden(true);
    swap.current = setTimeout(() => { setSel(null); wasOpen.current = false; setView(next); setHidden(false); },
      reducedMotion() ? 0 : 200);
  };
  useEffect(() => () => clearTimeout(swap.current), []);

  useEffect(() => { if (leaving) { setSel(null); setTip(null); } }, [leaving]);

  const open = n => { if (!vp.current.moved) setSel(n); };
  const tree = view === "tree", table = view === "table";
  return (
    <>
      <div id="wrap">
        <Canvas svgRef={svgRef} vp={vp.current} focus={!!sel} hidden={hidden || leaving || entering || table}
          label={tree ? `${L.sets} of ${task.title}` : `Graph of ideas tried on ${task.title}`}
          onBackground={close} onPanStart={() => setTip(null)}>
          {layout.edges.map(e => tree
            ? <Edge key={e.key} d={e.d} />
            : <Edge key={e.key} d={e.d} on={tip?.edge === e || (lineage.has(e.to.key) && lineage.has(e.from.key))}
                path={!!onPath && onPath.has(e.to.key) && onPath.has(e.from.key)}
                dim={!matching.has(e.to.key) || !matching.has(e.from.key)}
                onHover={(x, y) => setTip(x == null ? null : { edge: e, x, y })} />)}
          {layout.nodes.map(n => (
            <Node key={n.key} n={n} ref={el => { nodeEls.current[n.key] = el; }} selected={sel?.key === n.key}
              dim={!tree && !matching.has(n.key)} lineage={!tree && lineage.has(n.key)}
              onOpen={fromKey => (fromKey ? setSel(n) : open(n))} />
          ))}
        </Canvas>
      </div>
      <Header ref={topRef} tasks={tasks} task={task} ideas={ideas} view={view} pressed={pressed}
        onView={switchTo} onNavigate={onNavigate} filter={filter} onFilter={setFilter} matches={matching.size}
        showPath={showPath} onShowPath={bestId ? setShowPath : null} />
      <div className="panel zoom" hidden={table}>
        <button title="Zoom in" aria-label="Zoom in" onClick={() => vp.current.zoomMiddle(1 / 1.25)}>+</button>
        <span>{zoomPct}%</span>
        <button title="Zoom out" aria-label="Zoom out" onClick={() => vp.current.zoomMiddle(1.25)}>−</button>
        <button title="Fit the whole graph" onClick={() => vp.current.fit()}>Fit</button>
      </div>
      {tip && <EdgeTip {...tip} />}
      {table && !hidden && (
        <IdeaTable ideas={ideas} task={task} matching={matching} selected={sel?.key} top={tableTop}
          onOpen={id => setSel(ideaView.nodes.find(n => n.key === id))} />
      )}
      <button className="panel keyhint" onClick={() => setHelp(h => !h)} title="Keyboard shortcuts (?)">?</button>
      {help && (
        <div className="panel keys" role="dialog" aria-label="Keyboard shortcuts">
          <b>Keyboard shortcuts</b>
          <table><tbody>
            {[["/", "Search ideas"], ["t", "Switch idea graph / task tree"], ["l", "Switch idea graph / table"], ["b", "Path to the best idea"], ["f", "Fit the whole graph"],
              ["o", "Overview"], ["Tab, Enter", "Move between ideas, open one"], ["Esc", "Close details or this list"], ["?", "Show or hide this list"]]
              .map(([k, what]) => <tr key={k}><td><kbd>{k}</kbd></td><td>{what}</td></tr>)}
          </tbody></table>
        </div>
      )}
      <SidePanel ref={sideRef} sel={sel} task={task} ideas={ideas} onClose={close} />
    </>
  );
}
