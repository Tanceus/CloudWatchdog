import { useCallback, useState } from "react";
import { Link } from "react-router-dom";
import { createService, getServices } from "../api";
import { EmptyState, ErrorState, Layout, Loading } from "../components/Layout";
import { StatusBadge } from "../components/StatusBadge";
import { formatMs, useLiveData } from "../hooks";

export function Services() {
  const loader = useCallback(() => getServices(), []);
  const { data, error, loading, updatedAt, refresh } = useLiveData(loader);
  const [formError, setFormError] = useState(null);
  const [saving, setSaving] = useState(false);

  async function onCreate(event) {
    event.preventDefault();
    const form = event.currentTarget;
    const fields = new FormData(form);
    setSaving(true);
    setFormError(null);
    try {
      await createService({
        name: String(fields.get("name") || ""),
        url: String(fields.get("url") || ""),
        expected_status: Number(fields.get("expected_status") || 200),
        latency_threshold_ms: Number(fields.get("latency_threshold_ms") || 1000),
      });
      form.reset();
      await refresh();
    } catch (err) {
      setFormError(err.message);
    } finally {
      setSaving(false);
    }
  }

  let body;
  if (loading && !data) {
    body = <Loading />;
  } else if (error && !data) {
    body = <ErrorState message={error} onRetry={refresh} />;
  } else if (data) {
    body = (
      <>
        {error ? <p className="banner">Refresh failed: {error}. Showing the last successful read.</p> : null}
        <div className="page-head">
          <div>
            <p className="eyebrow">Services</p>
            <h1>Monitored endpoints</h1>
          </div>
        </div>
        <form className="add-form" onSubmit={onCreate}>
          <label>
            Name
            <input name="name" required maxLength={100} placeholder="billing-api" />
          </label>
          <label>
            URL
            <input name="url" required type="url" placeholder="https://example.com/health" />
          </label>
          <label>
            Expected status
            <input name="expected_status" type="number" min="100" max="599" defaultValue="200" />
          </label>
          <label>
            Latency threshold (ms)
            <input name="latency_threshold_ms" type="number" min="1" max="60000" defaultValue="1000" />
          </label>
          <button type="submit" disabled={saving}>
            {saving ? "Saving…" : "Add service"}
          </button>
          {formError ? <p className="form-error">{formError}</p> : null}
        </form>
        {data.length === 0 ? (
          <EmptyState title="No services yet." detail="Add an HTTP endpoint above. Status stays unknown until you run a check." />
        ) : (
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>Service</th>
                  <th>Status</th>
                  <th>Latency</th>
                  <th>Uptime</th>
                  <th>URL</th>
                </tr>
              </thead>
              <tbody>
                {data.map((service) => (
                  <tr key={service.id}>
                    <td>
                      <Link to={`/services/${service.id}`}>{service.name}</Link>
                    </td>
                    <td>
                      <StatusBadge isUp={service.status?.is_up} checked={Boolean(service.status)} />
                    </td>
                    <td>{formatMs(service.status?.response_time_ms)}</td>
                    <td>{service.uptime_percent === null ? "—" : `${service.uptime_percent}%`}</td>
                    <td className="url">{service.url}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </>
    );
  }

  return <Layout updatedAt={updatedAt}>{body}</Layout>;
}
