import { H, W } from "./layout.js";

// Zoom and pan through the svg's viewBox. Kept outside React state: it changes every animation frame, so it writes
// the viewBox attribute directly and only reports the zoom percentage back (onZoom).
const reduced = () => matchMedia("(prefers-reduced-motion: reduce)").matches;
export const cameraGlideDuration = () => reduced() ? 0 : 400;
export const cameraEase = progress => 1 - (1 - progress) ** 3;

export class Viewport {
  constructor(onZoom) {
    this.vb = { x: 0, y: 0, w: 1, h: 1, base: 1 };
    this.size = [1, 1];
    this.anim = 0;
    this.moved = false;  // true while (and just after) a drag, so the drag's click does not open a node
    this.onZoom = onZoom;
  }
  attach(svg, top) { this.svg = svg; this.top = top; }
  rect() { return this.svg.getBoundingClientRect(); }
  apply() {
    const v = this.vb;
    this.svg?.setAttribute("viewBox", `${v.x} ${v.y} ${v.w} ${v.h}`);
    this.onZoom(Math.round(v.base / v.w * 100));
  }
  stop() { cancelAnimationFrame(this.anim); }
  // the whole view, clear of the header panel at the top
  fitted() {
    const [FW, FH] = this.size, r = this.rect(), top = (this.top?.offsetHeight ?? 0) + 20, bot = 40, side = 60;
    const k = Math.min((r.width - 2 * side) / FW, (r.height - top - bot) / FH, 1.5), w = r.width / k, h = r.height / k;
    return { w, h, x: FW / 2 - w / 2, y: FH / 2 - h / 2 - (top - bot) / 2 / k };
  }
  fit() { this.stop(); this.vb = this.fitted(); this.vb.base = this.vb.w; this.apply(); }
  zoom(f, cx, cy) {
    this.stop();
    const v = this.vb, nw = Math.min(v.base * 4, Math.max(v.base / 4, v.w * f)), k = nw / v.w;
    v.x = cx - (cx - v.x) * k; v.y = cy - (cy - v.y) * k; v.w = nw; v.h *= k; this.apply();
  }
  zoomMiddle(f) { this.zoom(f, this.vb.x + this.vb.w / 2, this.vb.y + this.vb.h / 2); }
  toSvg(cx, cy) {
    const r = this.rect(), v = this.vb;
    return [v.x + (cx - r.left) / r.width * v.w, v.y + (cy - r.top) / r.height * v.h];
  }
  glide(to) {
    const from = { ...this.vb }, t0 = performance.now(), ms = cameraGlideDuration();
    this.stop();
    const frame = now => {
      const t = ms ? Math.min(1, Math.max(0, (now - t0) / ms)) : 1, e = cameraEase(t);
      for (const key in to) this.vb[key] = from[key] + (to[key] - from[key]) * e;
      this.apply();
      if (t < 1) this.anim = requestAnimationFrame(frame);
    };
    this.anim = requestAnimationFrame(frame);
  }
  // put the node in the middle of the canvas left of the details panel, zoomed in if it was small
  centerOn(n, panelWidth, dimensions) {
    const { width, height } = dimensions ?? { width: W, height: H };
    const r = this.rect(), free = r.width - panelWidth, vis = free > (dimensions ? 80 : W) ? free : r.width;
    let k = Math.max(r.width / this.vb.w, Math.min(1.25, vis / (width * 1.6)));
    if (dimensions) k = Math.min(k, (vis - 24) / width, (r.height - 48) / height);
    if (k <= 0) return;
    this.glide({ x: n.x + width / 2 - vis / 2 / k, y: n.y + height / 2 - r.height / 2 / k, w: r.width / k, h: r.height / k });
  }
}
