// Ancestry in the idea graph.
const byIdOf = ideas => Object.fromEntries(ideas.map(i => [i.id, i]));

// the idea and every idea it grew out of
export function ancestors(ideas, id) {
  const byId = byIdOf(ideas), seen = new Set();
  const walk = x => { if (!byId[x] || seen.has(x)) return; seen.add(x); byId[x].parents.forEach(walk); };
  walk(id);
  return seen;
}

// one chain from a root to the idea, following the first parent: [idea, ...] root first
export function chain(ideas, id) {
  const byId = byIdOf(ideas), out = [];
  for (let x = byId[id]; x && !out.includes(x); x = byId[x.parents[0]]) out.unshift(x);
  return out;
}
