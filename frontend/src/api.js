const rawBase = import.meta.env.VITE_API_BASE ?? "";
const API_BASE = rawBase.replace(/\/$/, "");

async function readResponse(response) {
  const contentType = response.headers.get("content-type") ?? "";
  const payload = contentType.includes("application/json")
    ? await response.json()
    : await response.text();

  if (!response.ok) {
    if (typeof payload === "string") {
      throw new Error(payload || `Request failed with ${response.status}`);
    }
    throw new Error(payload.detail?.message || payload.detail || "Request failed.");
  }

  return payload;
}

export async function apiFetch(path, { token, method = "GET", headers = {}, body } = {}) {
  const response = await fetch(`${API_BASE}${path}`, {
    method,
    headers: {
      ...(body instanceof FormData ? {} : { "Content-Type": "application/json" }),
      ...(token ? { Authorization: `Bearer ${token}` } : {}),
      ...headers,
    },
    body:
      body instanceof FormData || body === undefined || body === null
        ? body
        : JSON.stringify(body),
  });
  return readResponse(response);
}

export async function downloadFile(path, token) {
  const response = await fetch(`${API_BASE}${path}`, {
    headers: token ? { Authorization: `Bearer ${token}` } : {},
  });
  if (!response.ok) {
    throw new Error("Download failed.");
  }
  return response.blob();
}

export { API_BASE };
