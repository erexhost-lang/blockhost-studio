// src/lib/api.ts

export const API_BASE = '';

export function getToken(): string | null {
  if (typeof window === 'undefined') return null;
  return localStorage.getItem('token');
}

export function setToken(token: string) {
  if (typeof window !== 'undefined') {
    localStorage.setItem('token', token);
  }
}

export function removeToken() {
  if (typeof window !== 'undefined') {
    localStorage.removeItem('token');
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
  const token = getToken();
  const headers: Record<string, string> = {
    'Content-Type': 'application/json',
    ...(options.headers as Record<string, string> || {}),
  };

  if (token) {
    headers['Authorization'] = `Bearer ${token}`;
  }

  const res = await fetch(endpoint, {
    ...options,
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
      removeToken();
      window.location.href = '/login';
    }

    throw new ApiError(res.status, typeof message === 'string' ? message : JSON.stringify(message), errorData);
  }

  if (res.status === 204) {
    return null as any;
  }

  return res.json();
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
