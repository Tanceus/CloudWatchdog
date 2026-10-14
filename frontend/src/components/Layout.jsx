import { NavLink } from "react-router-dom";

export function Layout({ updatedAt, children }) {
  return (
    <div className="shell">
      <header className="topbar">
        <div className="brand">
          <span className="brand-mark" aria-hidden="true" />
          <div>
            <p className="brand-kicker">CloudWatchdog</p>
            <strong>Dashboard</strong>
          </div>
        </div>
        <nav className="nav">
          <NavLink to="/" end>
            Overview
          </NavLink>
          <NavLink to="/services">Services</NavLink>
          <a href="http://localhost:3000" target="_blank" rel="noreferrer">
            Grafana
          </a>
        </nav>
        <p className="refresh-note">
          {updatedAt ? `Updated ${updatedAt.toLocaleTimeString()}` : "Waiting for API"}
          <span> · refreshes every 10s</span>
        </p>
      </header>
      <main className="content">{children}</main>
    </div>
  );
}

export function Loading() {
  return <p className="state">Loading live data…</p>;
}

export function ErrorState({ message, onRetry }) {
  return (
    <div className="state state-error">
      <p>Could not load data from the API.</p>
      <p className="muted">{message}</p>
      {onRetry ? (
        <button type="button" onClick={onRetry}>
          Retry
        </button>
      ) : null}
    </div>
  );
}

export function EmptyState({ title, detail }) {
  return (
    <div className="state">
      <p>{title}</p>
      <p className="muted">{detail}</p>
    </div>
  );
}
