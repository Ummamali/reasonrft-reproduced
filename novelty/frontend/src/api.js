// Client for the backend's read-only REST API.
async function get(path) {
  const res = await fetch(path, { headers: { Accept: "application/json" } });
  const body = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(body.detail || `${res.status} ${res.statusText}`);
  return body;
}

const enc = encodeURIComponent;
export const getProject = () => get("/api/project");
export const getLiterature = () => get("/api/literature");
export const getTasks = () => get("/api/tasks");
export const getTask = id => get(`/api/tasks/${enc(id)}`);
export const getIdeas = id => get(`/api/tasks/${enc(id)}/ideas`);
export const getAttention = () => get("/api/attention");
export const getVersion = () => get("/api/version").then(r => r.version);
export const getAllIdeas = () => get("/api/ideas");
