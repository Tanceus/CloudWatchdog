const BASE = import.meta.env.VITE_API_BASE || "/api";

async function request(path, options = {}, allowed = []) {
  const response = await fetch(`${BASE}${path}`, {
    headers: { "Content-Type": "application/json", ...(options.headers || {}) },
    ...options,
  });
  const text = await response.text();
  let body = null;
  if (text) {
    try {
      body = JSON.parse(text);
    } catch {
      body = { detail: text };
    }
  }
  if (!response.ok && !allowed.includes(response.status)) {
    const detail = body?.detail;
    const message = typeof detail === "string" ? detail : `Request failed (${response.status})`;
    throw new Error(message);
  }
  return body;
}

export function getHealth() {
  return request("/health", {}, [503]);
}

export function getServices() {
  return request("/services");
}

export function getService(id) {
  return request(`/services/${id}`);
}

export function getChecks(id, limit = 20) {
  return request(`/checks/${id}?limit=${limit}`);
}

export function runCheck(id) {
  return request(`/checks/${id}`, { method: "POST" });
}

export function createService(payload) {
  return request("/services", { method: "POST", body: JSON.stringify(payload) });
}

export function deleteService(id) {
  return request(`/services/${id}`, { method: "DELETE" });
}
