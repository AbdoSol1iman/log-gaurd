const API_BASE = import.meta.env.VITE_API_BASE ?? "";

async function getJson(path) {
  const response = await fetch(`${API_BASE}${path}`, {
    headers: { Accept: "application/json" },
  });
  if (!response.ok) {
    throw new Error(`API returned ${response.status}`);
  }
  return response.json();
}

export function getModelInfo() {
  return getJson("/api/model");
}

export function getHealth() {
  return getJson("/api/health");
}
