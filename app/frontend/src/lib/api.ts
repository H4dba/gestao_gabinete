// Lightweight fetch-based API client (replaces the Atoms web-sdk).
// Attaches the session token as a Bearer header and exposes a small
// `client.apiCall.invoke` shim so existing call sites keep working.

const TOKEN_KEY = 'gabinete_token';

export function getApiBaseUrl(): string {
  // Empty string => same origin (nginx proxies /api to the backend in prod).
  return (import.meta.env.VITE_API_BASE_URL as string) || '';
}

export function getToken(): string {
  return localStorage.getItem(TOKEN_KEY) || '';
}

export interface InvokeOptions {
  url: string;
  method?: string;
  data?: unknown;
}

export class ApiError extends Error {
  status: number;
  data: any;
  constructor(status: number, data: any) {
    super((data && data.detail) || `HTTP ${status}`);
    this.status = status;
    this.data = data;
  }
}

async function invoke<T = any>({ url, method = 'GET', data }: InvokeOptions): Promise<{ data: T }> {
  const headers: Record<string, string> = {};
  const token = getToken();
  if (token) headers['Authorization'] = `Bearer ${token}`;

  let body: BodyInit | undefined;
  if (data !== undefined && data !== null) {
    headers['Content-Type'] = 'application/json';
    body = JSON.stringify(data);
  }

  const res = await fetch(getApiBaseUrl() + url, { method, headers, body });

  let parsed: any = null;
  const text = await res.text();
  if (text) {
    try {
      parsed = JSON.parse(text);
    } catch {
      parsed = text;
    }
  }

  if (!res.ok) {
    throw new ApiError(res.status, parsed ?? { detail: `HTTP ${res.status}` });
  }
  return { data: parsed as T };
}

export interface UploadedFile {
  key: string;
  url: string;
  filename: string;
  content_type: string;
}

async function postFile(endpoint: string, file: File): Promise<UploadedFile> {
  const form = new FormData();
  form.append('file', file);
  const headers: Record<string, string> = {};
  const token = getToken();
  if (token) headers['Authorization'] = `Bearer ${token}`;

  const res = await fetch(getApiBaseUrl() + endpoint, {
    method: 'POST',
    headers,
    body: form,
  });
  const parsed = await res.json().catch(() => null);
  if (!res.ok) throw new ApiError(res.status, parsed ?? { detail: 'Falha no upload' });
  return parsed;
}

export async function uploadFile(file: File): Promise<UploadedFile> {
  return postFile('/api/v1/files', file);
}

/** Upload restrito a PDF de até 5MB (currículos e protocolos). */
export async function uploadPdf(file: File): Promise<UploadedFile> {
  return postFile('/api/v1/files/pdf', file);
}

/** Download a file from an authenticated endpoint and trigger a save dialog. */
export async function downloadAuthed(url: string, filename: string): Promise<void> {
  const headers: Record<string, string> = {};
  const token = getToken();
  if (token) headers['Authorization'] = `Bearer ${token}`;
  const res = await fetch(getApiBaseUrl() + url, { headers });
  if (!res.ok) throw new ApiError(res.status, { detail: 'Falha ao exportar' });
  const blob = await res.blob();
  const objectUrl = URL.createObjectURL(blob);
  const link = document.createElement('a');
  link.href = objectUrl;
  link.download = filename;
  document.body.appendChild(link);
  link.click();
  document.body.removeChild(link);
  URL.revokeObjectURL(objectUrl);
}

export function fileUrl(key: string): string {
  if (!key) return '';
  if (key.startsWith('http') || key.startsWith('/api/')) return key;
  return `${getApiBaseUrl()}/api/v1/files/${key}`;
}

export const client = {
  apiCall: { invoke },
};
