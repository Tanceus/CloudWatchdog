import { useCallback, useEffect, useState } from "react";

const REFRESH_MS = 10000;

export function useLiveData(loader) {
  const [data, setData] = useState(null);
  const [error, setError] = useState(null);
  const [loading, setLoading] = useState(true);
  const [updatedAt, setUpdatedAt] = useState(null);

  const refresh = useCallback(async () => {
    try {
      const next = await loader();
      setData(next);
      setError(null);
      setUpdatedAt(new Date());
    } catch (err) {
      setError(err.message || "Could not reach the API");
    } finally {
      setLoading(false);
    }
  }, [loader]);

  useEffect(() => {
    refresh();
    const timer = setInterval(refresh, REFRESH_MS);
    return () => clearInterval(timer);
  }, [refresh]);

  return { data, error, loading, updatedAt, refresh };
}

export function formatTime(value) {
  if (!value) return "—";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return "—";
  return date.toLocaleString();
}

export function formatMs(value) {
  if (value === null || value === undefined) return "—";
  return `${Number(value).toFixed(0)} ms`;
}
