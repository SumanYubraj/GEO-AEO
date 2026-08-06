const TOKEN_KEY = "airpulse_token";

export function getToken(): string | null {
  return localStorage.getItem(TOKEN_KEY);
}
export function setToken(token: string): void {
  localStorage.setItem(TOKEN_KEY, token);
}
export function clearToken(): void {
  localStorage.removeItem(TOKEN_KEY);
}

export class ApiError extends Error {
  status: number;
  code: string;
  field?: string;
  constructor(message: string, status: number, code: string, field?: string) {
    super(message);
    this.status = status;
    this.code = code;
    this.field = field;
  }
}

interface Envelope<T> {
  data: T;
  meta: Record<string, unknown>;
  errors: { code: string; message: string; field?: string }[];
}

export async function api<T>(path: string, options: RequestInit = {}): Promise<T> {
  const token = getToken();
  const res = await fetch(`/api/v1${path}`, {
    ...options,
    headers: {
      "Content-Type": "application/json",
      ...(token ? { Authorization: `Bearer ${token}` } : {}),
      ...(options.headers || {}),
    },
  });

  let body: Envelope<T> | null = null;
  try {
    body = (await res.json()) as Envelope<T>;
  } catch {
    /* non-JSON response */
  }

  if (!res.ok || (body?.errors && body.errors.length > 0)) {
    const err = body?.errors?.[0];
    throw new ApiError(err?.message || res.statusText, res.status, err?.code || "ERROR", err?.field);
  }
  return (body as Envelope<T>).data;
}

export const apiGet = <T>(path: string) => api<T>(path);
export const apiPost = <T>(path: string, data?: unknown) =>
  api<T>(path, { method: "POST", body: data ? JSON.stringify(data) : undefined });
export const apiDelete = <T>(path: string) => api<T>(path, { method: "DELETE" });
export const apiPatch = <T>(path: string, data?: unknown) =>
  api<T>(path, { method: "PATCH", body: data ? JSON.stringify(data) : undefined });
export const apiPut = <T>(path: string, data?: unknown) =>
  api<T>(path, { method: "PUT", body: data ? JSON.stringify(data) : undefined });
