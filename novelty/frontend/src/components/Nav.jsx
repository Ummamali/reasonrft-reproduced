export const OVERVIEW = "overview";
export const LITERATURE = "literature";
export const TIMELINE = "literature/timeline";

export function follow(e, id, onNavigate) {
  if (e.button !== 0 || e.metaKey || e.ctrlKey || e.shiftKey || e.altKey) return;
  e.preventDefault();
  onNavigate(id);
}

export function MainNav({ taskId, current, onNavigate, onTasks }) {
  return (
    <nav className="main-nav" aria-label="Main navigation">
      <a href="/overview" aria-current={current === OVERVIEW ? "page" : undefined}
        onClick={e => follow(e, OVERVIEW, onNavigate)}>
        <svg viewBox="0 0 24 24" aria-hidden="true">
          <rect x="3" y="3" width="18" height="18" rx="2" />
          <path d="M3 9h18m-10 0v12" />
        </svg>
        Overview
      </a>
      {taskId && <a href={"/" + taskId} aria-current={current === "tasks" ? "page" : undefined}
        onClick={e => follow(e, taskId, onTasks)}>
        <svg viewBox="0 0 24 24" aria-hidden="true">
          <path d="M12 8v4m-6 4v-4h12v4" />
          <rect x="9" y="3" width="6" height="5" rx="1" />
          <rect x="3" y="16" width="6" height="5" rx="1" />
          <rect x="15" y="16" width="6" height="5" rx="1" />
        </svg>
        Tasks
      </a>}
      <a href="/literature" aria-current={current === LITERATURE ? "page" : undefined}
        onClick={e => follow(e, LITERATURE, onNavigate)}>
        <svg viewBox="0 0 24 24" aria-hidden="true">
          <path d="M6 3h9l4 4v14H6zm9 0v5h4M9 12h7m-7 4h7" />
        </svg>
        Literature
      </a>
    </nav>
  );
}

export default function Nav({ tasks, current, onNavigate }) {
  return (
    <nav aria-label="Tasks">
      {tasks.map(({ id, title }) => (
        <a key={id} href={"/" + id} aria-current={id === current ? "page" : undefined}
          onClick={e => follow(e, id, onNavigate)}>{title}</a>
      ))}
    </nav>
  );
}
