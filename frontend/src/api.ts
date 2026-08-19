import type { Capabilities, DocumentMeta, OperationResponse } from "./types";

const KEY_STORAGE = "udit_api_key";

export function apiBase(): string {
  return import.meta.env.VITE_API_URL ?? "";
}

export function getApiKey(): string {
  return localStorage.getItem(KEY_STORAGE) || "dev-key-change-me";
}

export function setApiKey(value: string): void {
  localStorage.setItem(KEY_STORAGE, value);
}

async function request<T>(path: string, init: RequestInit = {}): Promise<T> {
  const headers = new Headers(init.headers);
  headers.set("X-API-Key", getApiKey());
  if (init.body && !(init.body instanceof FormData) && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }
  const response = await fetch(`${apiBase()}${path}`, { ...init, headers });
  if (!response.ok) {
    let detail = response.statusText;
    try {
      const payload = await response.json();
      detail = payload.detail || JSON.stringify(payload);
    } catch {
      /* ignore */
    }
    throw new Error(detail);
  }
  if (response.status === 204) {
    return undefined as T;
  }
  return (await response.json()) as T;
}

export const api = {
  health: () => request<{ status: string; llm_enabled: boolean; model: string | null; version: string }>("/health"),
  capabilities: () => request<Capabilities>("/v1/capabilities"),
  listDocuments: () => request<{ items: DocumentMeta[]; total: number }>("/v1/documents"),
  upload: async (file: File) => {
    const body = new FormData();
    body.append("file", file);
    return request<DocumentMeta>("/v1/documents", { method: "POST", body });
  },
  getDocument: (id: string) => request<DocumentMeta>(`/v1/documents/${id}`),
  getText: (id: string) => request<{ id: string; filename: string; text: string; word_count: number }>(`/v1/documents/${id}/text`),
  remove: (id: string) => request<void>(`/v1/documents/${id}`, { method: "DELETE" }),
  summarize: (id: string, style = "brief") =>
    request<OperationResponse>(`/v1/documents/${id}/summarize`, {
      method: "POST",
      body: JSON.stringify({ style }),
    }),
  extract: (id: string) => request<OperationResponse>(`/v1/documents/${id}/extract`, { method: "POST" }),
  classify: (id: string) => request<OperationResponse>(`/v1/documents/${id}/classify`, { method: "POST" }),
  tables: (id: string) => request<OperationResponse>(`/v1/documents/${id}/tables`, { method: "POST" }),
  ask: (id: string, question: string) =>
    request<OperationResponse>(`/v1/documents/${id}/ask`, {
      method: "POST",
      body: JSON.stringify({ question }),
    }),
  structured: (id: string, instruction: string, json_schema?: Record<string, unknown>) =>
    request<OperationResponse>(`/v1/documents/${id}/structured`, {
      method: "POST",
      body: JSON.stringify({ instruction, json_schema }),
    }),
  compare: (left_id: string, right_id: string, focus?: string) =>
    request<OperationResponse>("/v1/compare", {
      method: "POST",
      body: JSON.stringify({ left_id, right_id, focus }),
    }),
};
