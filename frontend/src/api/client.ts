export const API_URL = (import.meta.env.VITE_API_URL || 'http://127.0.0.1:8000').replace(/\/+$/, '');

export class ApiError extends Error {
  constructor(message: string, public status = 0, public path?: string) { super(message); }
}

export function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null && !Array.isArray(value);
}

export function asApiError(error: unknown): ApiError {
  return error instanceof ApiError ? error : new ApiError('No pudimos comunicarnos con el servidor. Comprobá la conexión y reintentá.');
}

type Options = RequestInit & { token?: string; timeoutMs?: number };

// Una única entrada para cabeceras, errores, cancelación y comprobación de respuestas.
export async function requestJson<T>(path: string, parse: (data: unknown) => T, options: Options = {}): Promise<T> {
  const { token, timeoutMs = 20000, signal, ...init } = options;
  const controller = new AbortController();
  let timedOut = false;
  const cancel = () => controller.abort();
  if (signal?.aborted) cancel();
  signal?.addEventListener('abort', cancel, { once: true });
  const timer = window.setTimeout(() => { timedOut = true; controller.abort(); }, timeoutMs);
  try {
    const headers = new Headers(init.headers);
    if (token) headers.set('Authorization', `Bearer ${token}`);
    const response = await fetch(`${API_URL}${path}`, { ...init, headers, signal: controller.signal, cache: 'no-store', credentials: 'omit' });
    const data: unknown = await response.json().catch(() => null);
    if (!response.ok) {
      const detail = isRecord(data) ? (data.error ?? data.detail) : null;
      const message = isRecord(detail) && typeof detail.message === 'string' ? detail.message : `El servidor respondió con un error (${response.status}). Reintentá la operación.`;
      throw new ApiError(message, response.status, isRecord(detail) && typeof detail.path === 'string' ? detail.path : undefined);
    }
    return parse(data);
  } catch (error) {
    if (signal?.aborted) throw error;
    if (timedOut) throw new ApiError('El servidor tardó demasiado en responder.');
    throw asApiError(error);
  } finally {
    window.clearTimeout(timer);
    signal?.removeEventListener('abort', cancel);
  }
}
