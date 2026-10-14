import { useCallback } from "react";
import { Link } from "react-router-dom";
import { getChecks, getHealth, getServices } from "../api";
import { EmptyState, ErrorState, Layout, Loading } from "../components/Layout";
import { StatusBadge } from "../components/StatusBadge";
import { formatMs, formatTime, useLiveData } from "../hooks";

function averageLatency(services) {
  const samples = services
    .map((service) => service.status?.response_time_ms)
    .filter((value) => typeof value === "number");
  if (samples.length === 0) return null;
  return samples.reduce((sum, value) => sum + value, 0) / samples.length;
}

export function Overview() {
  const loader = useCallback(async () => {
    const [health, services] = await Promise.all([getHealth(), getServices()]);
    const checkGroups = await Promise.all(
      services.map(async (service) => {
        const checks = await getChecks(service.id, 10);
        return checks.filter((check) => !check.is_up).map((check) => ({ ...check, service }));
      }),
    );
    const failures = checkGroups
      .flat()
      .sort((a, b) => new Date(b.checked_at) - new Date(a.checked_at))
      .slice(0, 6);
    return { health, services, failures };
  }, []);

  const { data, error, loading, updatedAt, refresh } = useLiveData(loader);

  let body;
  if (loading && !data) {
    body = <Loading />;
  } else if (error && !data) {
    body = <ErrorState message={error} onRetry={refresh} />;
  } else if (data) {
    const { health, services, failures } = data;
    const up = services.filter((service) => service.status?.is_up).length;
    const down = services.filter((service) => service.status && !service.status.is_up).length;
    const apiOk = health.status === "ok";
    const overall = !apiOk || down > 0 ? "degraded" : services.length === 0 ? "idle" : "operational";
    const latency = averageLatency(services);
    const system = health.system;

    body = (
      <>
        {error ? <p className="banner">Refresh failed: {error}. Showing the last successful read.</p> : null}
        <section className={`overall overall-${overall}`}>
          <p className="eyebrow">Overall system status</p>
          <h1>{overall === "operational" ? "Operational" : overall === "idle" ? "No services yet" : "Needs attention"}</h1>
          <p>
            API {apiOk ? "healthy" : "degraded"} · database {health.database} · redis {health.redis}
          </p>
        </section>
        <section className="stats">
          <article>
            <p>Monitored services</p>
            <strong>{services.length}</strong>
          </article>
          <article>
            <p>Currently UP</p>
            <strong className="up">{up}</strong>
          </article>
          <article>
            <p>Currently DOWN</p>
            <strong className="down">{down}</strong>
          </article>
          <article>
            <p>Average response latency</p>
            <strong>{formatMs(latency)}</strong>
          </article>
        </section>
        <section className="usage-grid">
          <UsageMeter label="CPU usage" value={system.cpu_percent} threshold={80} />
          <UsageMeter label="Memory usage" value={system.memory_percent} threshold={80} />
          <UsageMeter label="Disk usage" value={system.disk_percent} threshold={90} />
        </section>
        <section className="panel">
          <div className="panel-head">
            <h2>Recent failures</h2>
            <Link to="/services">All services</Link>
          </div>
          {failures.length === 0 ? (
            <EmptyState title="No failed checks yet." detail="Failures appear here after a probe does not match the expected status." />
          ) : (
            <div className="table-wrap">
              <table>
                <thead>
                  <tr>
                    <th>Service</th>
                    <th>Status</th>
                    <th>Latency</th>
                    <th>When</th>
                    <th>Error</th>
                  </tr>
                </thead>
                <tbody>
                  {failures.map((check) => (
                    <tr key={check.id}>
                      <td>
                        <Link to={`/services/${check.service.id}`}>{check.service.name}</Link>
                      </td>
                      <td>
                        <StatusBadge isUp={false} checked />
                      </td>
                      <td>{formatMs(check.response_time_ms)}</td>
                      <td>{formatTime(check.checked_at)}</td>
                      <td>{check.error || `HTTP ${check.status_code}`}</td>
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

function UsageMeter({ label, value, threshold }) {
  const percent = Math.max(0, Math.min(100, Number(value) || 0));
  const hot = percent > threshold;
  return (
    <article className="meter">
      <div className="meter-label">
        <span>{label}</span>
        <strong>{percent.toFixed(1)}%</strong>
      </div>
      <div className="meter-track" role="meter" aria-valuenow={percent} aria-valuemin={0} aria-valuemax={100}>
        <span className={hot ? "meter-fill hot" : "meter-fill"} style={{ width: `${percent}%` }} />
      </div>
      <p className="muted">Alert above {threshold}%</p>
    </article>
  );
}
