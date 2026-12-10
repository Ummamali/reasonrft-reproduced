import { useEffect, useLayoutEffect, useMemo, useRef, useState } from "react";
import { getLiterature } from "../api.js";
import { Viewport } from "../viewport.js";
import Canvas from "./Canvas.jsx";
import LiteratureTimeline from "./LiteratureTimeline.jsx";
import { follow, LITERATURE, TIMELINE } from "./Nav.jsx";
import { DetailPanel } from "./SidePanel.jsx";

const PAPER_WIDTH = 236;
const PAPER_HEIGHT = 306;
const RING_GAP = 350;
const MIN_PAPERS_FOR_CIRCLE = 5;
const PAPER_CLASSES = {
  core: { ring: 0, label: "Core", scale: 1 },
  related: { ring: 1, label: "Related", scale: 0.8 },
  background: { ring: 2, label: "Background", scale: 0.62 },
};

function arrange(papers, columns) {
  const entries = papers.map(paper => {
    const legacyClass = paper.ring === 0 ? "core" : paper.ring > 1 ? "background" : "related";
    const category = PAPER_CLASSES[paper.classification ?? legacyClass];
    return { paper, category, width: PAPER_WIDTH * category.scale, height: PAPER_HEIGHT * category.scale };
  }).sort((a, b) => a.category.ring - b.category.ring);

  const positions = [];
  if (papers.length >= MIN_PAPERS_FOR_CIRCLE) {
    let previousRadius = 0;
    for (const { ring } of Object.values(PAPER_CLASSES)) {
      const group = entries.filter(entry => entry.category.ring === ring);
      const count = group.length;
      if (!count) continue;
      const spacing = count > 1 ? RING_GAP / (2 * Math.sin(Math.PI / count)) : 0;
      const radius = ring === 0 ? spacing : Math.max(spacing, previousRadius + RING_GAP);
      previousRadius = radius;
      group.forEach((entry, index) => {
        const angle = index * 2 * Math.PI / count - Math.PI / 2;
        positions.push({ ...entry, cx: Math.cos(angle) * radius, cy: Math.sin(angle) * radius });
      });
    }
  } else {
    const gap = 20;
    for (let start = 0; start < entries.length; start += columns) {
      const row = entries.slice(start, start + columns);
      const center = row[0];
      let left = -center.width / 2;
      let right = center.width / 2;
      const cy = Math.floor(start / columns) * (PAPER_HEIGHT + 48);
      positions.push({ ...center, cx: 0, cy });
      row.slice(1).forEach((entry, index) => {
        const cx = index % 2 === 0 ? left - gap - entry.width / 2 : right + gap + entry.width / 2;
        if (index % 2 === 0) left -= gap + entry.width;
        else right += gap + entry.width;
        positions.push({ ...entry, cx, cy });
      });
    }
  }

  const halfWidth = Math.max(PAPER_WIDTH / 2, ...positions.map(n => Math.abs(n.cx) + n.width / 2));
  const top = Math.min(-PAPER_HEIGHT / 2, ...positions.map(n => n.cy - n.height / 2));
  const bottom = Math.max(PAPER_HEIGHT / 2, ...positions.map(n => n.cy + n.height / 2)) + 24;
  return {
    size: [2 * halfWidth, bottom - top],
    nodes: positions.map(n => ({ ...n, x: halfWidth + n.cx - n.width / 2, y: n.cy - top - n.height / 2 })),
  };
}

export default function Literature({ projectTitle, current, onNavigate }) {
  const [papers, setPapers] = useState([]);
  const [status, setStatus] = useState("Loading papers…");
  const [zoom, setZoom] = useState(100);
  const [selectedPaper, setSelectedPaper] = useState(null);
  const lastPaper = useRef(null);
  const triggerRef = useRef(null);
  const panelRef = useRef(null);
  const wasOpen = useRef(false);
  const [columns, setColumns] = useState(5);
  const svgRef = useRef(null);
  const headerRef = useRef(null);
  const viewport = useRef(null);
  viewport.current ??= new Viewport(setZoom);
  const vp = viewport.current;
  const { nodes, size } = useMemo(() => arrange(papers, columns), [papers, columns]);
  const timeline = current === TIMELINE;
  const openPaper = (paper, trigger) => {
    lastPaper.current = paper;
    triggerRef.current = trigger;
    setSelectedPaper(paper);
  };
  const closePaper = () => {
    setSelectedPaper(null);
    triggerRef.current?.focus({ preventScroll: true });
  };

  useEffect(() => {
    if (!selectedPaper) return;
    panelRef.current.scrollTop = 0;
    panelRef.current.querySelector("#sideclose").focus({ preventScroll: true });
    const onKey = event => {
      if (event.key === "Escape") closePaper();
    };
    addEventListener("keydown", onKey);
    return () => removeEventListener("keydown", onKey);
  }, [selectedPaper]);

  useEffect(() => {
    document.title = `${timeline ? "Timeline · " : ""}Literature · ${projectTitle}`;
  }, [projectTitle, timeline]);
  useEffect(() => {
    let live = true;
    getLiterature().then(items => {
      if (!live) return;
      setPapers(items);
      setStatus(items.length ? "" : "No papers have been added yet.");
    }, error => {
      if (live) setStatus(`Could not load papers. ${error.message}`);
    });
    return () => { live = false; };
  }, []);

  useLayoutEffect(() => {
    if (timeline) return;
    const svg = svgRef.current;
    vp.attach(svg, headerRef.current);
    vp.size = size;
    const fit = () => {
      setColumns(svg.clientWidth < 510 ? 1 : svg.clientWidth < 880 ? 3 : 5);
      vp.fit();
      const node = nodes.find(({ paper }) => paper === lastPaper.current);
      if (wasOpen.current && node) vp.centerOn(node, panelRef.current.offsetWidth, node);
    };
    fit();
    const resize = new ResizeObserver(fit);
    resize.observe(svg);
    return () => { resize.disconnect(); vp.stop(); };
  }, [nodes, size, timeline, vp]);

  useEffect(() => {
    if (timeline) {
      wasOpen.current = false;
      return;
    }
    const node = nodes.find(({ paper }) => paper === selectedPaper);
    if (node) {
      vp.centerOn(node, panelRef.current.offsetWidth, node);
      wasOpen.current = true;
    } else if (wasOpen.current) {
      vp.glide(vp.fitted());
      wasOpen.current = false;
    }
  }, [nodes, selectedPaper, timeline, vp]);

  return (
    <main aria-labelledby="literature-title">
      {timeline ? <div className="timeline-canvas">
        <LiteratureTimeline papers={papers} onSelect={openPaper} selectedPaper={selectedPaper} panelRef={panelRef} />
      </div> : <div id="wrap">
        <Canvas svgRef={svgRef} vp={vp} role="group" label="Research papers arranged by impact" focus={Boolean(selectedPaper)}
          onBackground={selectedPaper ? closePaper : undefined}>
          {nodes.map(({ paper, category, x, y, width, height }) => (
              <g key={paper.pdf} className={selectedPaper === paper ? "node paper-node sel" : "node paper-node"} role="button" tabIndex={0}
                aria-pressed={selectedPaper === paper}
                aria-label={`${category.label} paper: ${paper.title}`}
                onClick={event => { if (!vp.moved) openPaper(paper, event.currentTarget); }}
                onKeyDown={event => {
                  if (event.key !== "Enter" && event.key !== " ") return;
                  event.preventDefault();
                  openPaper(paper, event.currentTarget);
                }}
                transform={`translate(${x} ${y})`}>
                <title>{paper.title}</title>
                <rect width={width} height={height} rx="3" />
                <image href={paper.cover} width={width} height={height} />
                <text x={width / 2} y={height + 22} textAnchor="middle">{category.label}</text>
              </g>
          ))}
        </Canvas>
      </div>}
      <header id="top" className="panel" ref={headerRef}>
        <h1 id="literature-title">Literature</h1>
        <nav aria-label="Literature views">
          {[[LITERATURE, "Papers"], [TIMELINE, "Timeline"]].map(([path, label]) => (
            <a key={path} href={"/" + path} aria-current={path === current ? "page" : undefined}
              onClick={event => follow(event, path, onNavigate)}>{label}</a>
          ))}
        </nav>
        <p className="sub">{status || `${papers.length} ${papers.length === 1 ? "paper" : "papers"}`}</p>
      </header>
      {!timeline && papers.length > 0 && <div className="panel zoom">
        <button aria-label="Zoom in" onClick={() => vp.zoomMiddle(1 / 1.25)}>+</button>
        <span>{zoom}%</span>
        <button aria-label="Zoom out" onClick={() => vp.zoomMiddle(1.25)}>−</button>
        <button aria-label="Fit papers" title="Fit papers" onClick={() => vp.fit()}>↔</button>
      </div>}
      <DetailPanel panelRef={panelRef} open={Boolean(selectedPaper)} label="Paper details" onClose={closePaper}>
        {lastPaper.current && <PaperDetails paper={lastPaper.current} />}
      </DetailPanel>
    </main>
  );
}

function PaperDetails({ paper }) {
  const venue = paper.venue?.trim();
  const arxivOnly = venue ? /^arxiv\b/i.test(venue) : /^https?:\/\/arxiv\.org\//i.test(paper.pdf);
  return (
    <div className="paper-details">
      <h3>
        {paper.title}{" "}
        {(arxivOnly || venue) && <span className={`pill ${arxivOnly ? "v-base" : "v-pro"}`}>
          {arxivOnly ? "arXiv preprint" : venue}
        </span>}
        {" "}<span className="paper-links">
          <a href={paper.pdf} target="_blank" rel="noreferrer" aria-label="Open PDF" title="Open PDF">
            <svg viewBox="0 0 24 24" aria-hidden="true" fill="none" stroke="currentColor" strokeWidth="1.6"
              strokeLinecap="round" strokeLinejoin="round">
              <path d="M6 3h9l4 4v14H6zM15 3v5h4M9 12h7M9 16h7" />
            </svg>
          </a>
          {paper.github && <a href={paper.github} target="_blank" rel="noreferrer" aria-label="Go to GitHub" title="Go to GitHub">
            <svg viewBox="0 0 24 24" aria-hidden="true" fill="currentColor">
              <path d="M12 .75a11.25 11.25 0 0 0-3.56 21.92c.56.1.77-.24.77-.54v-2.1c-3.13.68-3.79-1.33-3.79-1.33-.51-1.3-1.25-1.65-1.25-1.65-1.02-.7.08-.68.08-.68 1.13.08 1.72 1.15 1.72 1.15 1 1.72 2.63 1.22 3.27.93.1-.73.39-1.22.71-1.5-2.5-.29-5.13-1.25-5.13-5.56 0-1.23.44-2.24 1.15-3.02-.12-.28-.5-1.43.11-2.98 0 0 .94-.3 3.09 1.15a10.7 10.7 0 0 1 5.63 0c2.15-1.45 3.09-1.15 3.09-1.15.61 1.55.23 2.7.11 2.98.71.78 1.15 1.79 1.15 3.02 0 4.32-2.63 5.27-5.14 5.55.4.35.77 1.03.77 2.08v3.11c0 .3.2.65.77.54A11.25 11.25 0 0 0 12 .75Z" />
            </svg>
          </a>}
        </span>
      </h3>
      <p className="paper-authors">{paper.authors}</p>
      {paper.tasks?.length > 0 && (
        <section className="paper-tasks" aria-label="Target tasks">
          <h4>Target tasks</h4>
          <ul>{paper.tasks.map(task => {
            const datasets = paper.task_datasets?.[task];
            return (
              <li key={task}>
                {task}
                {datasets && <div className="paper-task-datasets">
                  {datasets.training?.length > 0 && <div><span>Training</span> {datasets.training.join(", ")}</div>}
                  {datasets.evaluation?.length > 0 && <div><span>Evaluation</span> {datasets.evaluation.join(", ")}</div>}
                </div>}
              </li>
            );
          })}</ul>
        </section>
      )}
    </div>
  );
}
