// Tabs: the overview, then one per task. A plain click switches page without reloading.
export const OVERVIEW = "overview";

export default function Nav({ tasks, current, onNavigate }) {
  const go = (e, id) => {
    if (e.button !== 0 || e.metaKey || e.ctrlKey || e.shiftKey || e.altKey) return;  // let the browser open a new tab
    e.preventDefault();
    onNavigate(id);
  };
  const tab = (id, title) => (
    <a key={id} href={"/" + id} aria-current={id === current ? "page" : undefined} onClick={e => go(e, id)}>{title}</a>
  );
  return <nav aria-label="Pages">{tab(OVERVIEW, "Overview")}{tasks.map(t => tab(t.id, t.title))}</nav>;
}
