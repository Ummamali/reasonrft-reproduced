// Where every node and arrow goes, for the two views. Pure functions of the data (plus text measuring).
export const W = 200, H = 74, GX = 70, GY = 34, PAD = 20;
const COL = W + GX, DROP = H + 100, IN = 30, ROW = H + 20;

// node titles are 600 13px in the body font (see .node .t in styles.css)
let ctx;
function width(text) {
  ctx ??= document.createElement("canvas").getContext("2d");
  ctx.font = '600 13px Inter, "Segoe UI", system-ui, sans-serif';
  return ctx.measureText(text).width;
}
// A title wider than the node is wrapped onto two lines (the second cut with "…" if still too long).
export function titleLines(title, max = W - 24) {
  if (width(title) <= max) return [title];
  const words = title.split(" ");
  let k = 1;
  for (; k < words.length; k++) if (width(words.slice(0, k + 1).join(" ")) > max) break;
  let rest = words.slice(k).join(" "), two = rest;
  while (width(two) > max && rest.length > 1) { rest = rest.slice(0, -1); two = rest.trimEnd() + "…"; }
  return [words.slice(0, k).join(" "), two];
}

const curve = (p, n) => {
  const x1 = p.x + W, y1 = p.y + H / 2, x2 = n.x, y2 = n.y + H / 2, mx = (x1 + x2) / 2;
  return `M${x1} ${y1} C${mx} ${y1} ${mx} ${y2} ${x2 - 2} ${y2}`;
};

// Idea graph: one column per depth (longest chain of parents), each column centred vertically.
export function ideaLayout(ideas) {
  if (!ideas.length) return { nodes: [], edges: [], size: [W + 2 * PAD, H + 2 * PAD] };
  const byId = Object.fromEntries(ideas.map(n => [n.id, n])), depth = {};
  const d = id => depth[id] ??= byId[id].parents.length ? 1 + Math.max(...byId[id].parents.map(d)) : 0;
  const cols = {};
  ideas.forEach(n => (cols[d(n.id)] ??= []).push(n));
  const maxDepth = Math.max(...Object.values(depth)), maxRows = Math.max(...Object.values(cols).map(c => c.length));
  const nodes = ideas.map(idea => {
    const c = cols[depth[idea.id]];
    return { key: idea.id, idea, title: idea.title, lines: titleLines(idea.title),
      x: PAD + depth[idea.id] * COL, y: PAD + (c.indexOf(idea) + (maxRows - c.length) / 2) * (H + GY) };
  });
  const at = Object.fromEntries(nodes.map(n => [n.key, n]));
  const edges = nodes.flatMap(n => n.idea.parents.map(pid => ({ key: pid + ">" + n.key, from: at[pid], to: n, d: curve(at[pid], n) })));
  return { nodes, edges, size: [PAD * 2 + (maxDepth + 1) * W + maxDepth * GX, PAD * 2 + maxRows * H + (maxRows - 1) * GY] };
}

// Task tree: the task at the top, one child per test set in a row below it, and each set's question types stacked
// under it (a row of all of them would be too wide to read). i is the test set (-1 the task), j the question type.
export function treeLayout(task, setsLabel) {
  const sets = task.about.sets, groups = task.about.groups || [];
  const most = Math.max(0, ...groups.map(g => g.length));
  const node = (key, x, y, title, meta, i, j) => ({ key, x, y, title, meta, i, j, lines: titleLines(title) });
  const root = node("root", PAD + (sets.length - 1) * COL / 2, PAD, task.title, sets.length + " " + setsLabel, -1);
  const leaves = sets.map(([split, dataset, size], i) => node("set" + i, PAD + i * COL, PAD + DROP, split, dataset + " · " + size, i));
  const edges = leaves.map(n => ({ key: "root>" + n.key, d: `M${root.x + W / 2} ${root.y + H} L${n.x + W / 2} ${n.y - 2}` }));
  const types = leaves.flatMap(p => (groups[p.i] || []).map((t, j) => {
    const n = node(`set${p.i}-${j}`, p.x + IN, p.y + H + 30 + j * ROW, t.name, t.size, p.i, j);
    edges.push({ key: p.key + ">" + n.key, d: `M${p.x + IN / 2} ${p.y + H} V${n.y + H / 2} H${n.x - 2}` });
    return n;
  }));
  return { nodes: [root, ...leaves, ...types], edges,
    size: [PAD * 2 + sets.length * COL - GX + IN, PAD * 2 + DROP + H + (most ? 30 + most * ROW - 20 : 0)] };
}
