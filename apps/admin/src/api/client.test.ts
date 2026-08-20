import { describe, expect, it, vi } from 'vitest';

import { createApiClient } from './client';

const tokenResponse = {
  access_token: 'access-token',
  refresh_token: 'refresh-token',
  token_type: 'bearer',
  expires_in: 900,
  user: {
    id: '7fe601af-5dcc-4428-bd8a-6f59259e222d',
    username: 'admin',
    full_name: '内容管理员',
    clearance_level: 30,
    is_active: true,
    roles: ['admin'],
    permissions: ['brief:read', 'brief:write', 'brief:publish'],
  },
};

describe('admin api client', () => {
  it('logs in and persists the returned session', async () => {
    const fetchMock = vi.fn<typeof fetch>().mockResolvedValue(
      new Response(JSON.stringify(tokenResponse), {
        headers: { 'Content-Type': 'application/json' },
        status: 200,
      }),
    );
    const client = createApiClient({ baseUrl: '/api/v1', fetchImpl: fetchMock });

    const session = await client.login('Admin', 'correct-password');

    expect(session.user.username).toBe('admin');
    expect(JSON.parse(localStorage.getItem('herun-admin-session') ?? '{}')).toMatchObject({
      accessToken: 'access-token',
      refreshToken: 'refresh-token',
    });
    expect(fetchMock).toHaveBeenCalledWith(
      '/api/v1/auth/login',
      expect.objectContaining({
        body: JSON.stringify({ username: 'Admin', password: 'correct-password' }),
        method: 'POST',
      }),
    );
  });

  it('uploads html as multipart without overriding the browser content type', async () => {
    localStorage.setItem(
      'herun-admin-session',
      JSON.stringify({
        accessToken: 'access-token',
        refreshToken: 'refresh-token',
        user: tokenResponse.user,
      }),
    );
    const publishedBrief = {
      id: 'brief-id',
      title: 'A股盘前早会报告',
      brief_date: '2026-08-19',
      summary: '今日先看组合影响。',
      payload: { summary: '今日先看组合影响。', highlights: [], sections: [] },
      classification: 'internal',
      classification_level: 10,
      status: 'published',
      version: 1,
      author_id: tokenResponse.user.id,
      reviewer_id: null,
      publisher_id: tokenResponse.user.id,
      archived_by: null,
      review_requested_at: null,
      published_at: '2026-08-19T06:02:00Z',
      archived_at: null,
      review_notes: null,
      archive_reason: null,
      created_at: '2026-08-19T06:02:00Z',
      updated_at: '2026-08-19T06:02:00Z',
    };
    const fetchMock = vi.fn<typeof fetch>().mockResolvedValue(
      new Response(JSON.stringify(publishedBrief), {
        headers: { 'Content-Type': 'application/json' },
        status: 201,
      }),
    );
    const client = createApiClient({ baseUrl: '/api/v1', fetchImpl: fetchMock });
    const file = new File(['<html></html>'], '2026-08-19.html', { type: 'text/html' });

    const result = await client.uploadBrief(file);

    expect(result.status).toBe('published');
    const [, request] = fetchMock.mock.calls[0];
    expect(request?.body).toBeInstanceOf(FormData);
    expect(new Headers(request?.headers).get('Authorization')).toBe('Bearer access-token');
    expect(new Headers(request?.headers).has('Content-Type')).toBe(false);
  });

  it('clears an expired session and exposes the backend error message', async () => {
    localStorage.setItem(
      'herun-admin-session',
      JSON.stringify({
        accessToken: 'expired',
        refreshToken: 'refresh-token',
        user: tokenResponse.user,
      }),
    );
    const fetchMock = vi.fn<typeof fetch>().mockResolvedValue(
      new Response(
        JSON.stringify({
          error: { code: 'AUTH_INVALID_TOKEN', message: '登录已过期，请重新登录', details: {} },
        }),
        { headers: { 'Content-Type': 'application/json' }, status: 401 },
      ),
    );
    const client = createApiClient({ baseUrl: '/api/v1', fetchImpl: fetchMock });

    await expect(client.listBriefs()).rejects.toEqual(
      expect.objectContaining({
        code: 'AUTH_INVALID_TOKEN',
        message: '登录已过期，请重新登录',
      }),
    );
    expect(localStorage.getItem('herun-admin-session')).toBeNull();
  });

  it('requests admin briefs from the dedicated management endpoint with filters', async () => {
    localStorage.setItem(
      'herun-admin-session',
      JSON.stringify({
        accessToken: 'access-token',
        refreshToken: 'refresh-token',
        user: tokenResponse.user,
      }),
    );
    const fetchMock = vi.fn<typeof fetch>().mockResolvedValue(
      new Response(JSON.stringify({ items: [], page: 2, page_size: 50, total: 0 }), {
        headers: { 'Content-Type': 'application/json' },
        status: 200,
      }),
    );
    const client = createApiClient({ baseUrl: '/api/v1', fetchImpl: fetchMock });

    await client.listAdminBriefs({
      page: 2,
      pageSize: 50,
      query: '半导体',
      status: 'published',
      dateFrom: '2026-08-19',
      dateTo: '2026-08-20',
    });

    expect(fetchMock).toHaveBeenCalledWith(
      '/api/v1/admin/briefs?page=2&page_size=50&status=published&query=%E5%8D%8A%E5%AF%BC%E4%BD%93&date_from=2026-08-19&date_to=2026-08-20',
      expect.objectContaining({
        headers: expect.any(Headers),
      }),
    );
  });

  it('downloads the original html with bearer auth and triggers a browser download', async () => {
    localStorage.setItem(
      'herun-admin-session',
      JSON.stringify({
        accessToken: 'access-token',
        refreshToken: 'refresh-token',
        user: tokenResponse.user,
      }),
    );
    const fetchMock = vi.fn<typeof fetch>().mockResolvedValue(
      new Response(new Blob(['<html>日报</html>'], { type: 'text/html' }), {
        headers: { 'Content-Type': 'text/html' },
        status: 200,
      }),
    );
    const createObjectURL = vi.fn(() => 'blob:brief');
    const revokeObjectURL = vi.fn();
    const click = vi.fn();
    const appendChild = vi.spyOn(document.body, 'appendChild');
    const removeChild = vi.spyOn(document.body, 'removeChild');
    const createElement = vi.spyOn(document, 'createElement');

    vi.stubGlobal('URL', {
      createObjectURL,
      revokeObjectURL,
    });
    createElement.mockImplementation(((tagName: string) => {
      const element = document.createElementNS('http://www.w3.org/1999/xhtml', tagName);
      if (tagName === 'a') {
        Object.defineProperty(element, 'click', { value: click });
      }
      return element;
    }) as typeof document.createElement);

    const client = createApiClient({ baseUrl: '/api/v1', fetchImpl: fetchMock });

    await client.downloadBriefSource('brief-id', '2026-08-19_A股盘前早会报告.html');

    expect(fetchMock).toHaveBeenCalledWith(
      '/api/v1/admin/briefs/brief-id/source',
      expect.objectContaining({
        headers: expect.any(Headers),
      }),
    );
    expect(createObjectURL).toHaveBeenCalled();
    expect(click).toHaveBeenCalled();
    expect(appendChild).toHaveBeenCalled();
    expect(removeChild).toHaveBeenCalled();
    expect(revokeObjectURL).toHaveBeenCalledWith('blob:brief');

    appendChild.mockRestore();
    removeChild.mockRestore();
    createElement.mockRestore();
    vi.unstubAllGlobals();
  });
});
