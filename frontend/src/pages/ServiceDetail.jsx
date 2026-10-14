import { useCallback, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { deleteService, getChecks, getService, runCheck } from "../api";
import { ErrorState, Layout, Loading } from "../components/Layout";
import { StatusBadge } from "../components/StatusBadge";
import { formatMs, formatTime, useLiveData } from "../hooks";

export function ServiceDetail() {
  const { id } = useParams();
  const navigate = useNavigate();
  const [actionError, setActionError] = useState(null);
  const [busy, setBusy] = useState(false);

  const loader = useCallback(async () => {
    const [service, checks] = await Promise.all([getService(id), getChecks(id, 20)]);
    return { service, checks };
  }, [id]);

  const { data, error, loading, updatedAt, refresh } = useLiveData(loader);

  async function onCheck() {
    setBusy(true);
    setActionError(null);
    try {
      await runCheck(id);
      await refresh();
    } catch (err) {
      setActionError(err.message);
    } finally {
      setBusy(false);
    }
  }

  async function onDelete() {
    if (!window.confirm("Delete this service and its stored checks?")) return;
    setBusy(true);
    setActionError(null);
    try {
      await deleteService(id);
      navigate("/services");
    } catch (err) {
      setActionError(err.message);
      setBusy(false);
    }
  }

  let body;
  if (loading && !data) {
    body = <Loading />;
  } else if (error && !data) {
    body = <ErrorState message={error} onRetry={refresh} />;
  } else if (data) {
    const { service, checks } = data;
    const failures = checks.filter((check) => !check.is_up);
    const samples = checks.map((check) => check.response_time_ms);
    const average = samples.length ? samples.reduce((sum, value) => sum + value, 0) / samples.length : null;

    body = (
      <>
        {error ? <p className="banner">Refresh failed: {error}. Showing the last successful read.</p> : null}
        <p className="back">
          <Link to="/services">Services</Link>
        </p>
        <div className="page-head">
          <div>
            <p className="eyebrow">Service detail</p>
            <h1>{service.name}</h1>
            <p className="url">{service.url}</p>
          </div>
          <div className="actions">
            <button type="button" onClick={onCheck} disabled={busy}>
              {busy ? "Working…" : "Run check"}
            </button>
            <button type="button" className="ghost" onClick={onDelete} disabled={busy}>
              Delete
            </button>
          </div>
        </div>
        {actionError ? <p className="banner">{actionError}</p> : null}
        <section className="detail-status">
          <StatusBadge isUp={service.status?.is_up} checked={Boolean(service.status)} />
          <div>
            <p>Current response time</p>
            <strong>{formatMs(service.status?.response_time_ms)}</strong>
          </div>
          <div>
            <p>Last check</p>
            <strong>{formatTime(service.status?.checked_at)}</strong>
          </div>
          <div>
            <p>Status code</p>
            <strong>{service.status?.status_code ?? "—"}</strong>
          </div>
        </section>
        <section className="stats">
          <article>
            <p>Uptime</p>
            <strong>{service.uptime_percent === null ? "—" : `${service.uptime_percent}%`}</strong>
          </article>
          <article>
            <p>Average latency</p>
            <strong>{formatMs(average)}</strong>
          </article>
          <article>
            <p>Failures in view</p>
            <strong className="down">{failures.length}</strong>
          </article>
          <article>
            <p>Latency threshold</p>
            <strong>{formatMs(service.latency_threshold_ms)}</strong>
          </article>
        </section>
        <section className="panel">
          <div className="panel-head">
            <h2>Failures</h2>
          </div>
          {failures.length === 0 ? (
            <p className="state">No failures in the recent checks.</p>
          ) : (
            <ul className="fail-list">
              {failures.map((check) => (
                <li key={check.id}>
                  <StatusBadge isUp={false} checked />
                  <span>{formatTime(check.checked_at)}</span>
                  <span>{check.error || `HTTP ${check.status_code}`}</span>
                </li>
              ))}
            </ul>
          )}
        </section>
        <section className="panel">
          <div className="panel-head">
            <h2>Recent health checks</h2>
          </div>
          {checks.length === 0 ? (
            <p className="state">No checks stored yet. Run a check to probe this URL.</p>
          ) : (
            <div className="table-wrap">
              <table>
                <thead>
                  <tr>
                    <th>Status</th>
                    <th>Code</th>
                    <th>Latency</th>
                    <th>When</th>
                    <th>Error</th>
                  </tr>
                </thead>
                <tbody>
                  {checks.map((check) => (
                    <tr key={check.id}>
                      <td>
                        <StatusBadge isUp={check.is_up} checked />
                      </td>
                      <td>{check.status_code ?? "—"}</td>
                      <td>{formatMs(check.response_time_ms)}</td>
                      <td>{formatTime(check.checked_at)}</td>
                      <td>{check.error || "—"}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </section>
      </>
    );
  }

  return <Layout updatedAt={updatedAt}>{body}</Layout>;
}
