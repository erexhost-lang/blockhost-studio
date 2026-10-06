// src/lib/api.ts
//
// Dashboard sessions use an HttpOnly cookie set by the backend on login
// (studio_token). No token is ever readable by page JavaScript, so a leaked
// preview or XSS cannot steal the session. Same-origin fetch sends the cookie
// automatically — no Authorization header needed.

export const API_BASE = '';

/** True when the dashboard holds a valid session cookie. */
export async function checkSession(): Promise<boolean> {
  if (typeof window === 'undefined') return false;
  try {
    const res = await fetch('/api/auth/me', { credentials: 'same-origin' });
    return res.ok;
  } catch {
    return false;
  }
}

export async function logout(): Promise<void> {
  try {
    await fetch('/api/auth/logout', { method: 'POST', credentials: 'same-origin' });
  } catch {
    // ignore — navigation proceeds regardless
  }
}

export class ApiError extends Error {
  status: number;
  data: any;

  constructor(status: number, message: string, data: any = null) {
    super(message);
    this.status = status;
    this.data = data;
    this.name = 'ApiError';
  }
}

export async function apiFetch<T = any>(endpoint: string, options: RequestInit = {}): Promise<T> {
  const headers: Record<string, string> = {
    'Content-Type': 'application/json',
    ...(options.headers as Record<string, string> || {}),
  };

  const res = await fetch(endpoint, {
    ...options,
    credentials: 'same-origin',
    headers,
  });

  if (!res.ok) {
    let errorData: any = null;
    try {
      errorData = await res.json();
    } catch {
      errorData = { detail: res.statusText };
    }

    const message = errorData?.detail?.message || errorData?.detail || errorData?.message || 'API request failed';

    if (res.status === 401 && typeof window !== 'undefined' && !window.location.pathname.startsWith('/login')) {
      window.location.href = '/login';
    }

    throw new ApiError(res.status, typeof message === 'string' ? message : JSON.stringify(message), errorData);
  }

  if (res.status === 204) {
    return null as any;
  }

  return res.json();
}

// Preview isolation: previews live on a dedicated origin so generated apps can
// never read the dashboard's localStorage. The editor mints a short-lived
// bootstrap token (owner-only) and appends it as ?pt= to the preview URL; the
// preview origin exchanges it for an HttpOnly cookie.
export const PREVIEW_ORIGIN =
  (typeof process !== 'undefined' && process.env.NEXT_PUBLIC_PREVIEW_ORIGIN) || '';

export function previewBase(projectId: string): string {
  const origin = PREVIEW_ORIGIN || (typeof window !== 'undefined' ? window.location.origin : '');
  return `${origin}/preview/${projectId}`;
}

export async function mintPreviewToken(projectId: string): Promise<{ token: string; expires_in: number }> {
  return apiFetch(`/api/projects/${projectId}/preview-token`, { method: 'POST' });
}

// Data models
export interface User {
  id: string;
  email: string;
  name: string;
  plan: string;
  is_active: boolean;
  blockcoin_balance: number;
  email_verified: boolean;
  created_at: string;
}

export interface Project {
  id: string;
  owner_id: string;
  name: string;
  description: string;
  status: string;
  sandbox_port: number | null;
  blockhost_project_id: string | null;
  blockhost_deployment_id: string | null;
  blockhost_database_id: string | null;
  created_at: string;
  updated_at: string;
}

export interface ChatMessage {
  id?: string;
  project_id?: string;
  role: 'user' | 'assistant' | 'system';
  content: string;
  reasoning?: string;
  tool_calls?: any;
  created_at?: string;
}

export interface FileItem {
  path: string;
  name: string;
  is_dir: boolean;
  size?: number | null;
  depth: number;
}

export interface VersionItem {
  id: string;
  project_id: string;
  message: string;
  created_at: string;
}

export interface TableInfo {
  name: string;
  row_count: number;
}

export interface TableDataResponse {
  columns: string[];
  rows: Record<string, any>[];
  total: number;
  limit: number;
  offset: number;
}
