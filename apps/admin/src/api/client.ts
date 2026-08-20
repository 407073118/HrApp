import type {
  AdminBriefListFilters,
  AdminSession,
  ApiErrorPayload,
  BriefListResponse,
  BriefRead,
  TokenPairResponse,
  UploadBriefOptions,
} from './types';

const SESSION_STORAGE_KEY = 'herun-admin-session';

type ApiClientOptions = {
  baseUrl?: string;
  fetchImpl?: typeof fetch;
  storage?: Storage;
};

export class ApiError extends Error {
  readonly code: string;
  readonly details: Record<string, unknown>;
  readonly status: number;

  constructor(
    message: string,
    options: { code: string; details?: Record<string, unknown>; status: number },
  ) {
    super(message);
    this.name = 'ApiError';
    this.code = options.code;
    this.details = options.details ?? {};
    this.status = options.status;
  }
}

export function createApiClient(options: ApiClientOptions = {}) {
  const baseUrl = (options.baseUrl ?? import.meta.env.VITE_API_BASE_URL ?? '/api/v1').replace(
    /\/$/,
    '',
  );
  const fetchImpl = options.fetchImpl ?? fetch;
  const storage = options.storage ?? localStorage;

  function getSession(): AdminSession | null {
    const serialized = storage.getItem(SESSION_STORAGE_KEY);
    if (!serialized) return null;
    try {
      const session = JSON.parse(serialized) as Partial<AdminSession>;
      if (!session.accessToken || !session.refreshToken || !session.user) {
        storage.removeItem(SESSION_STORAGE_KEY);
        return null;
      }
      return session as AdminSession;
    } catch {
      storage.removeItem(SESSION_STORAGE_KEY);
      return null;
    }
  }

  function saveSession(session: AdminSession): void {
    storage.setItem(SESSION_STORAGE_KEY, JSON.stringify(session));
  }

  function clearSession(): void {
    storage.removeItem(SESSION_STORAGE_KEY);
  }

  async function request<T>(
    path: string,
    init: RequestInit = {},
    options: { authenticated?: boolean } = {},
  ): Promise<T> {
    const headers = new Headers(init.headers);
    headers.set('Accept', 'application/json');
    if (init.body && !(init.body instanceof FormData) && !headers.has('Content-Type')) {
      headers.set('Content-Type', 'application/json');
    }
    if (options.authenticated) {
      const session = getSession();
      if (!session) {
        throw new ApiError('请先登录管理后台', {
          code: 'AUTH_SESSION_MISSING',
          status: 401,
        });
      }
      headers.set('Authorization', `Bearer ${session.accessToken}`);
    }

    const response = await fetchImpl(`${baseUrl}${path}`, { ...init, headers });
    const body = (await response.json().catch(() => ({}))) as T & ApiErrorPayload;
    if (!response.ok) {
      if (response.status === 401) clearSession();
      throw new ApiError(body.error?.message ?? '请求失败，请稍后重试', {
        code: body.error?.code ?? 'REQUEST_FAILED',
        details: body.error?.details,
        status: response.status,
      });
    }
    return body;
  }

  async function login(username: string, password: string): Promise<AdminSession> {
    const tokens = await request<TokenPairResponse>('/auth/login', {
      body: JSON.stringify({ username, password }),
      method: 'POST',
    });
    const session: AdminSession = {
      accessToken: tokens.access_token,
      refreshToken: tokens.refresh_token,
      user: tokens.user,
    };
    saveSession(session);
    return session;
  }

  async function logout(): Promise<void> {
    const session = getSession();
    if (!session) return;
    try {
      await request<void>(
        '/auth/logout',
        {
          body: JSON.stringify({ refresh_token: session.refreshToken }),
          method: 'POST',
        },
        { authenticated: true },
      );
    } finally {
      clearSession();
    }
  }

  async function listBriefs(page = 1, pageSize = 20): Promise<BriefListResponse> {
    return request<BriefListResponse>(`/briefs?page=${page}&page_size=${pageSize}`, {}, {
      authenticated: true,
    });
  }

  async function listAdminBriefs(
    filters: AdminBriefListFilters = {},
  ): Promise<BriefListResponse> {
    const params = new URLSearchParams();
    params.set('page', String(filters.page ?? 1));
    params.set('page_size', String(filters.pageSize ?? 20));
    if (filters.status) params.set('status', filters.status);
    if (filters.query) params.set('query', filters.query);
    if (filters.dateFrom) params.set('date_from', filters.dateFrom);
    if (filters.dateTo) params.set('date_to', filters.dateTo);
    return request<BriefListResponse>(`/admin/briefs?${params.toString()}`, {}, {
      authenticated: true,
    });
  }

  async function uploadBrief(
    file: File,
    options: UploadBriefOptions = {},
  ): Promise<BriefRead> {
    const form = new FormData();
    form.set('file', file);
    if (options.briefDate) form.set('brief_date', options.briefDate);
    if (options.title) form.set('title', options.title);
    if (options.classification) form.set('classification', options.classification);
    return request<BriefRead>(
      '/admin/briefs/import',
      { body: form, method: 'POST' },
      { authenticated: true },
    );
  }

  async function downloadBriefSource(briefId: string, filename: string): Promise<void> {
    const session = getSession();
    if (!session) {
      throw new ApiError('请先登录管理后台', {
        code: 'AUTH_SESSION_MISSING',
        status: 401,
      });
    }

    const response = await fetchImpl(`${baseUrl}/admin/briefs/${briefId}/source`, {
      headers: new Headers({
        Accept: 'text/html',
        Authorization: `Bearer ${session.accessToken}`,
      }),
    });

    if (!response.ok) {
      clearSessionIfUnauthorized(response.status);
      const body = (await response.json().catch(() => ({}))) as ApiErrorPayload;
      throw new ApiError(body.error?.message ?? '下载原始 HTML 失败，请稍后重试', {
        code: body.error?.code ?? 'REQUEST_FAILED',
        details: body.error?.details,
        status: response.status,
      });
    }

    const blob = await response.blob();
    const objectUrl = URL.createObjectURL(blob);
    const link = document.createElement('a');
    link.href = objectUrl;
    link.download = filename;
    document.body.appendChild(link);
    link.click();
    document.body.removeChild(link);
    URL.revokeObjectURL(objectUrl);
  }

  function clearSessionIfUnauthorized(status: number): void {
    if (status === 401) clearSession();
  }

  return {
    clearSession,
    downloadBriefSource,
    getSession,
    listAdminBriefs,
    listBriefs,
    login,
    logout,
    uploadBrief,
  };
}

export type AdminApiClient = ReturnType<typeof createApiClient>;
