import { ApiError, isRecord, requestJson } from './client';

export interface HealthResponse { status: 'ok'; service: string; version: string; }

export function getHealth(signal: AbortSignal): Promise<HealthResponse> {
  return requestJson('/api/health', data => {
    if (!isRecord(data) || data.status !== 'ok' || typeof data.service !== 'string' || typeof data.version !== 'string') {
      throw new ApiError('La API devolvió una respuesta inesperada.');
    }
    return data as unknown as HealthResponse;
  }, { signal, timeoutMs: 8000 });
}
