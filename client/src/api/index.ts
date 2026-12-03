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

export const api = {
  health: (signal?: AbortSignal) => request<Health>("/health", { signal }),
  status: (signal?: AbortSignal) => request<SystemStatus>("/api/status", { signal }),
};
