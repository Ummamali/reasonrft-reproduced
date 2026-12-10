import { useCallback, useEffect, useLayoutEffect, useMemo, useRef, useState } from "react";
import { cameraEase, cameraGlideDuration } from "../viewport.js";

const monthFormat = new Intl.DateTimeFormat(undefined, { month: "short", timeZone: "UTC" });
const dateFormat = new Intl.DateTimeFormat(undefined, { dateStyle: "medium", timeZone: "UTC" });
const monthIndex = date => date.getUTCFullYear() * 12 + date.getUTCMonth();
const monthStart = index => new Date(Date.UTC(Math.floor(index / 12), index % 12, 1));
const monthPosition = date => {
  const index = monthIndex(date);
  return index + (date - monthStart(index)) / (monthStart(index + 1) - monthStart(index));
};
function localToday() {
  const now = new Date();
  return Date.UTC(now.getFullYear(), now.getMonth(), now.getDate());
}
const PREVIEW_WIDTH = 140;
const MARKER_GAP = 24;
const MIN_ZOOM = 0.5;
const MAX_ZOOM = 8;
const ZOOM_STEP = 1.25;

export default function LiteratureTimeline({ papers, onSelect, selectedPaper, panelRef }) {
  const viewportRef = useRef(null);
  const drag = useRef(null);
  const animation = useRef(0);
  const previousView = useRef(null);
  const [visibleWidth, setVisibleWidth] = useState(0);
  const [camera, setCamera] = useState(null);
  const [today, setToday] = useState(localToday);
  const datedPapers = useMemo(() => papers.filter(paper => paper.first_published)
    .map(paper => ({ paper, date: new Date(paper.first_published + "T00:00:00Z") }))
    .sort((a, b) => a.date - b.date), [papers]);
  const todayMonth = monthPosition(new Date(today));
  const firstMonth = Math.min(monthIndex(datedPapers[0]?.date ?? new Date(today)) - 2, todayMonth - 4);
  const fitSpan = (todayMonth - firstMonth) / 0.94;
  const fitCenter = firstMonth + fitSpan / 2;
  const baseScale = Math.max(Number.EPSILON, visibleWidth / fitSpan);
  const { center, zoom } = camera ?? { center: fitCenter, zoom: 1 };
  const cameraRef = useRef(null);
  cameraRef.current = camera;
  const monthWidth = baseScale * zoom;
  const leftMonth = center - visibleWidth / (2 * monthWidth);
  const rightMonth = center + visibleWidth / (2 * monthWidth);
  const todayX = (todayMonth - leftMonth) * monthWidth;

  useEffect(() => {
    const refresh = () => setToday(localToday());
    const interval = setInterval(refresh, 60_000);
    addEventListener("focus", refresh);
    return () => {
      clearInterval(interval);
      removeEventListener("focus", refresh);
    };
  }, []);

  useLayoutEffect(() => {
    const element = viewportRef.current;
    const resize = new ResizeObserver(() => setVisibleWidth(element.clientWidth));
    setVisibleWidth(element.clientWidth);
    resize.observe(element);
    return () => resize.disconnect();
  }, []);

  const zoomBy = useCallback((factor, offset = 0) => {
    cancelAnimationFrame(animation.current);
    setCamera(previous => {
      const current = previous ?? { center: fitCenter, zoom: 1 };
      const next = Math.min(MAX_ZOOM, Math.max(MIN_ZOOM, current.zoom * factor));
      if (next === current.zoom) return previous;
      const anchorMonth = current.center + offset / (baseScale * current.zoom);
      return { center: anchorMonth - offset / (baseScale * next), zoom: next };
    });
  }, [baseScale, fitCenter]);

  const panBy = useCallback(pixels => {
    cancelAnimationFrame(animation.current);
    setCamera(previous => {
      const current = previous ?? { center: fitCenter, zoom: 1 };
      return { ...current, center: current.center + pixels / (baseScale * current.zoom) };
    });
  }, [baseScale, fitCenter]);

  useLayoutEffect(() => {
    if (!visibleWidth) return;
    const from = cameraRef.current ?? { center: fitCenter, zoom: 1 };
    let target;
    if (selectedPaper?.first_published) {
      previousView.current ??= { camera: cameraRef.current };
      const bounds = viewportRef.current.getBoundingClientRect();
      const panelLeft = document.documentElement.clientWidth - panelRef.current.offsetWidth;
      const freeWidth = Math.min(bounds.width, panelLeft - bounds.left);
      const workWidth = freeWidth >= 80 ? freeWidth : bounds.width;
      const paperMonth = monthPosition(new Date(selectedPaper.first_published + "T00:00:00Z"));
      const offset = (bounds.width - workWidth) / 2;
      target = { center: paperMonth + offset / (baseScale * from.zoom), zoom: from.zoom };
    } else if (previousView.current) {
      target = previousView.current.camera;
      previousView.current = null;
    } else {
      return;
    }

    const to = target ?? { center: fitCenter, zoom: 1 };
    const duration = cameraGlideDuration();
    const start = performance.now();
    const frame = now => {
      const progress = duration ? Math.min(1, (now - start) / duration) : 1;
      const eased = cameraEase(progress);
      if (progress === 1) {
        setCamera(target);
        return;
      }
      setCamera({
        center: from.center + (to.center - from.center) * eased,
        zoom: from.zoom + (to.zoom - from.zoom) * eased,
      });
      animation.current = requestAnimationFrame(frame);
    };
    animation.current = requestAnimationFrame(frame);
    return () => cancelAnimationFrame(animation.current);
  }, [baseScale, fitCenter, panelRef, selectedPaper, visibleWidth]);

  useLayoutEffect(() => {
    const element = viewportRef.current;
    const wheel = event => {
      if ((event.ctrlKey || event.metaKey) && event.deltaY) {
        event.preventDefault();
        const offset = event.clientX - element.getBoundingClientRect().left - element.clientWidth / 2;
        zoomBy(event.deltaY < 0 ? ZOOM_STEP : 1 / ZOOM_STEP, offset);
      } else {
        const delta = event.deltaX || (event.shiftKey ? event.deltaY : 0);
        if (!delta) return;
        event.preventDefault();
        const unit = event.deltaMode === 1 ? 16 : event.deltaMode === 2 ? element.clientWidth : 1;
        panBy(delta * unit);
      }
    };
    element.addEventListener("wheel", wheel, { passive: false });
    return () => element.removeEventListener("wheel", wheel);
  }, [panBy, zoomBy]);

  const labelEvery = [1, 2, 3, 6, 12].find(interval => interval * monthWidth >= 54) ?? 12;
  const entries = datedPapers.map(({ paper, date }) => ({
    paper, date, x: (monthPosition(date) - leftMonth) * monthWidth,
  }));

  const firstTick = Math.floor(leftMonth);
  const tickCount = Math.ceil(rightMonth) - firstTick;
  const laneEnds = [];
  const markers = entries.map((entry, index) => {
    const { x } = entry;
    const distance = Math.min(x - (entries[index - 1]?.x ?? -Infinity), (entries[index + 1]?.x ?? Infinity) - x);
    if (x < 0 || x >= visibleWidth) return null;
    const preview = visibleWidth >= 480 && distance >= PREVIEW_WIDTH + 20;
    let lane = laneEnds.findIndex(end => x - end >= MARKER_GAP);
    if (lane < 0) lane = laneEnds.length;
    laneEnds[lane] = x;
    return { ...entry, lane, preview };
  });

  return (
    <>
      <div className="timeline-scroll" ref={viewportRef} tabIndex={0} aria-label="Paper timeline. Drag or use the arrow keys to pan."
        onKeyDown={event => {
          if (event.target !== event.currentTarget || !["ArrowLeft", "ArrowRight"].includes(event.key)) return;
          event.preventDefault();
          panBy(event.key === "ArrowLeft" ? -monthWidth : monthWidth);
        }}
        onPointerDown={event => {
          if (event.button !== 0 || event.target.closest("button")) return;
          drag.current = { id: event.pointerId, x: event.clientX };
          event.currentTarget.setPointerCapture(event.pointerId);
        }}
        onPointerMove={event => {
          if (drag.current?.id !== event.pointerId || drag.current.x === event.clientX) return;
          panBy(drag.current.x - event.clientX);
          drag.current.x = event.clientX;
        }}
        onLostPointerCapture={() => { drag.current = null; }}>
        <div className={`timeline-chart${selectedPaper ? " has-selection" : ""}`}
          style={{ minHeight: Math.max(280, laneEnds.length * 32 + 100) }}>
          <div className="timeline-axis" aria-hidden="true">
            {Array.from({ length: tickCount }, (_, index) => {
              const tick = firstTick + index;
              const month = monthStart(tick);
              const showYear = month.getUTCMonth() === 0 || index === Math.ceil(leftMonth) - firstTick;
              return (
                <div key={tick} className="timeline-month" style={{ left: (tick - leftMonth) * monthWidth }}>
                  {(showYear || month.getUTCMonth() % labelEvery === 0) && monthFormat.format(month)}
                  {showYear && <strong>{month.getUTCFullYear()}</strong>}
                </div>
              );
            })}
          </div>
          {todayX >= 0 && todayX < visibleWidth && (
            <div className="timeline-today" style={{ left: todayX }}>
              <time dateTime={new Date(today).toISOString().slice(0, 10)}
                title={dateFormat.format(today)}>Today</time>
            </div>
          )}
          {markers.filter(Boolean).map(({ paper, date, x, lane, preview }) => {
            const label = `${paper.title} · ${dateFormat.format(date)}`;
            return (
              <div className="timeline-entry" key={paper.pdf} style={{ left: x, "--marker-lane": lane, "--preview-width": `${PREVIEW_WIDTH}px` }}>
                <button className="timeline-paper" type="button"
                  aria-pressed={selectedPaper === paper}
                  onClick={event => onSelect(paper, event.currentTarget)} title={label} aria-label={label}>
                  {preview && <img src={paper.cover} alt="" />}
                </button>
                <span className="timeline-paper-label" aria-hidden="true">{label}</span>
              </div>
            );
          })}
        </div>
        {datedPapers.length < papers.length && <p className="timeline-note">
          {papers.length - datedPapers.length} {papers.length - datedPapers.length === 1 ? "paper has" : "papers have"} no first-version release date.
        </p>}
      </div>
      <div className="panel zoom" role="group" aria-label="Timeline zoom">
        <button type="button" aria-label="Zoom in" title="Zoom in" disabled={zoom >= MAX_ZOOM}
          onClick={() => zoomBy(ZOOM_STEP)}>+</button>
        <span aria-live="polite">{Math.round(zoom * 100)}%</span>
        <button type="button" aria-label="Zoom out" title="Zoom out" disabled={zoom <= MIN_ZOOM}
          onClick={() => zoomBy(1 / ZOOM_STEP)}>−</button>
        <button type="button" title="Reset timeline zoom" onClick={() => {
          cancelAnimationFrame(animation.current);
          previousView.current = null;
          setCamera(null);
        }}>Reset</button>
      </div>
    </>
  );
}
