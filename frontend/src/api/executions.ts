import { BASES, OUTCOMES, type Tomography } from '../domain/comparison';
import { ApiError, isRecord, requestJson } from './client';

export const PAGE_SIZE = 10;
export const MAX_FILE_BYTES = 1048576;
export type Execution = {
  id: string; filename: string; display_name: string; description: string;
  uploaded_at: string; byte_size: number; sha256: string;
  circuit_label: string; mode: string | null; endian: string;
  device: unknown; acquisition_interval: { start: string; end: string } | null;
};
export type ExecutionPage = { items: Execution[]; total: number; limit: number; offset: number };
export type UploadResult = { created: boolean; execution: Execution };

function invalid(): never { throw new ApiError('La API devolvió datos inesperados. Actualizá la página o revisá la versión del servidor.'); }
function parseExecution(data: unknown): Execution {
  if (!isRecord(data)) return invalid();
  for (const key of ['id', 'filename', 'display_name', 'description', 'uploaded_at', 'sha256', 'circuit_label', 'endian']) {
    if (typeof data[key] !== 'string') return invalid();
  }
  if (!Number.isSafeInteger(data.byte_size) || (data.byte_size as number) < 0 || !('device' in data)) return invalid();
  if (data.mode !== null && typeof data.mode !== 'string') return invalid();
  const interval = data.acquisition_interval;
  if (interval !== null && (!isRecord(interval) || typeof interval.start !== 'string' || typeof interval.end !== 'string')) return invalid();
  return data as Execution;
}
function parsePage(data: unknown): ExecutionPage {
  if (!isRecord(data) || !Array.isArray(data.items)) return invalid();
  for (const key of ['total', 'limit', 'offset']) {
    if (!Number.isSafeInteger(data[key]) || (data[key] as number) < 0) return invalid();
  }
  return { items: data.items.map(parseExecution), total: data.total as number, limit: data.limit as number, offset: data.offset as number };
}
export function listExecutions(token: string, offset: number, signal: AbortSignal) {
  return requestJson(`/api/executions?limit=${PAGE_SIZE}&offset=${offset}`, parsePage, { token, signal });
}
export function uploadExecution(token: string, file: File, name: string, description: string, signal: AbortSignal) {
  const query = new URLSearchParams({ filename: file.name, display_name: name, description });
  return requestJson(`/api/executions?${query}`, (data): UploadResult => {
    if (!isRecord(data) || data.stored !== true || typeof data.created !== 'boolean') return invalid();
    return { created: data.created, execution: parseExecution(data.execution) };
  }, { token, signal, method: 'POST', body: file, headers: { 'Content-Type': 'application/octet-stream' }, timeoutMs: 45000 });
}

// Comprobaciones rápidas de interfaz. El backend decide si la tomografía es válida.
export function checkFile(file: File): string | null {
  if (!file.name.toLowerCase().endsWith('.json')) return 'Elegí un archivo con extensión .json.';
  if (file.size > MAX_FILE_BYTES) return 'El archivo supera 1 MiB (1.048.576 bytes).';
  if (file.size === 0) return 'El archivo está vacío.';
  return null;
}

export type ExecutionDetail = Execution & {
  normalized: Tomography;
  expanded_zeros: Record<string, string[]>;
  warnings: { code: string; path: string; message: string }[];
};

function parseDetail(data: unknown): ExecutionDetail {
  const summary = parseExecution(data);
  if (!isRecord(data) || !isRecord(data.normalized) || !isRecord(data.expanded_zeros) || !Array.isArray(data.warnings)) return invalid();
  const normalized = data.normalized;
  if (normalized.qubits !== 3 || typeof normalized.circuit_label !== 'string' || typeof normalized.endian !== 'string' || !isRecord(normalized.measurements)) return invalid();
  if (Object.keys(normalized.measurements).length !== BASES.length) return invalid();
  for (const basis of BASES) {
    const entry = normalized.measurements[basis];
    if (!isRecord(entry) || !isRecord(entry.counts) || Object.keys(entry.counts).length !== OUTCOMES.length) return invalid();
    for (const outcome of OUTCOMES) {
      const value = entry.counts[outcome];
      if (typeof value !== 'number' || !Number.isFinite(value) || value < 0) return invalid();
    }
  }
  for (const [basis, keys] of Object.entries(data.expanded_zeros)) {
    if (!BASES.includes(basis) || !Array.isArray(keys) || keys.some(key => typeof key !== 'string' || !OUTCOMES.includes(key))) return invalid();
  }
  for (const warning of data.warnings) {
    if (!isRecord(warning) || ['code', 'path', 'message'].some(key => typeof warning[key] !== 'string')) return invalid();
  }
  return { ...summary, normalized: normalized as Tomography, expanded_zeros: data.expanded_zeros as Record<string, string[]>, warnings: data.warnings as ExecutionDetail['warnings'] };
}

export function getExecution(token: string, id: string, signal: AbortSignal) {
  return requestJson(`/api/executions/${encodeURIComponent(id)}`, parseDetail, { token, signal });
}
