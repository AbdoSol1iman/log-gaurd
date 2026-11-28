const API_BASE = import.meta.env.VITE_API_BASE ?? "http://localhost:8000";

export class ApiError extends Error {
  constructor(message, { status = 0, code = "NETWORK_ERROR", details = {} } = {}) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.code = code;
    this.details = details;
  }
}

async function requestJson(path, options = {}) {
  let response;
  try {
    response = await fetch(`${API_BASE}${path}`, {
      ...options,
      headers: {
        Accept: "application/json",
        ...options.headers,
      },
    });
  } catch {
    throw new ApiError(
      "Cannot reach the API server. Make sure the backend is running.",
    );
  }

  let data = null;
  try {
    data = await response.json();
  } catch {
    data = null;
  }

  if (!response.ok) {
    const err = data?.error;
    throw new ApiError(err?.message || `API returned ${response.status}`, {
      status: response.status,
      code: err?.code || "API_ERROR",
      details: err?.details || {},
    });
  }

  return data;
}

export function getHealth() {
  return requestJson("/api/health");
}

export function getModelInfo() {
  return requestJson("/api/model");
}

export function createAnalysis(file, threshold) {
  const formData = new FormData();
  formData.append("file", file);
  if (threshold !== undefined && threshold !== null && String(threshold).trim() !== "") {
    formData.append("threshold", String(threshold).trim());
  }
  return requestJson("/api/analyses", {
    method: "POST",
    body: formData,
  });
}

export function getAnalysisStatus(analysisId) {
  return requestJson(`/api/analyses/${encodeURIComponent(analysisId)}`);
}

export function cancelAnalysis(analysisId) {
  return requestJson(`/api/analyses/${encodeURIComponent(analysisId)}/cancel`, {
    method: "POST",
  });
}

export function listAnalyses() {
  return requestJson("/api/analyses");
}

export function getAnalysisResults(
  analysisId,
  { page = 1, pageSize = 50, sort = "score_desc", flaggedOnly = false, q = "" } = {},
) {
  const params = new URLSearchParams({
    page: String(page),
    page_size: String(pageSize),
    sort,
    flagged_only: String(Boolean(flaggedOnly)),
  });
  if (q && q.trim()) {
    params.set("q", q.trim());
  }
  return requestJson(
    `/api/analyses/${encodeURIComponent(analysisId)}/results?${params.toString()}`,
  );
}

export function formatThreshold(value) {
  const num = Number(value);
  return Number.isFinite(num) ? num.toFixed(4) : "--";
}

export function getBlockDetail(analysisId, blockId) {
  return requestJson(
    `/api/analyses/${encodeURIComponent(analysisId)}/blocks/${encodeURIComponent(blockId)}`,
  );
}
