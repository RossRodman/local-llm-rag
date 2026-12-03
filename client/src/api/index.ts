export interface Health {
  status: "ok";
  uptime: number;
}

export interface Component {
  name: "database" | "ollama";
  ok: boolean;
  version: string | null;
  error: string | null;
}

export interface Model {
  role: "chat" | "embeddings";
  name: string;
  installed: boolean | null;
}

export interface SystemStatus {
  status: "ok" | "degraded";
  components: Component[];
  models: Model[];
}

export interface Document {
  id: number;
  path: string;
  title: string | null;
  pages: number;
  chunk_count: number;
  size_bytes: number;
  status: "indexed" | "failed";
  error: string | null;
  indexed_at: string;
}

export interface DocumentDetail extends Document {
  sha256: string;
  index_version: string;
}

export interface Passage {
  ordinal: number;
  page_start: number;
  page_end: number;
  text: string;
}

export interface PassagePage {
  total: number;
  passages: Passage[];
}

export interface IndexProgress {
  file: string;
  files_done: number;
  files_total: number;
  chunks_done: number;
  chunks_total: number;
}

export interface SyncReport {
  started_at: string;
  finished_at: string;
  added: number;
  updated: number;
  unchanged: number;
  removed: number;
  failed: number;
  error: string | null;
}

export interface IndexerState {
  running: boolean;
  progress: IndexProgress | null;
  last_sync: SyncReport | null;
  watch_interval: number;
}

export interface DocumentList {
  documents: Document[];
  indexer: IndexerState;
}

export class ApiError extends Error {
  readonly status: number;

  constructor(status: number, message: string) {
    super(message);
    this.name = "ApiError";
    this.status = status;
  }
}

export function describeError(body: unknown): string | null {
  if (!body || typeof body !== "object") return null;

  for (const key of ["detail", "error", "message"] as const) {
    if (key in body) {
      const value: unknown = body[key as keyof typeof body];
      if (typeof value === "string") return value;
    }
  }

  return null;
}

async function request<T>(url: string, init?: RequestInit): Promise<T> {
  const response = await fetch(url, {
    ...init,
    headers: {
      Accept: "application/json",
      ...(init?.body ? { "Content-Type": "application/json" } : {}),
      ...init?.headers,
    },
  });

  if (!response.ok) {
    const body: unknown = await response.json().catch(() => null);

    throw new ApiError(
      response.status,
      describeError(body) ?? `${init?.method ?? "GET"} ${url} failed (${response.status})`,
    );
  }

  return (await response.json()) as T;
}

export function documentFileUrl(id: number, page?: number): string {
  return `/api/documents/${id}/file${page ? `#page=${page}` : ""}`;
}

export const api = {
  health: (signal?: AbortSignal) => request<Health>("/health", { signal }),
  status: (signal?: AbortSignal) => request<SystemStatus>("/api/status", { signal }),
  documents: (signal?: AbortSignal) => request<DocumentList>("/api/documents", { signal }),
  document: (id: number, signal?: AbortSignal) =>
    request<DocumentDetail>(`/api/documents/${id}`, { signal }),
  passages: (id: number, offset: number, limit: number, signal?: AbortSignal) =>
    request<PassagePage>(`/api/documents/${id}/passages?offset=${offset}&limit=${limit}`, {
      signal,
    }),
  syncDocuments: () => request<IndexerState>("/api/documents/sync", { method: "POST" }),
};
