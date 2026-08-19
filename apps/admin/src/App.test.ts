import { flushPromises, mount } from '@vue/test-utils';
import { beforeEach, describe, expect, it, vi } from 'vitest';

import type { AdminSession, BriefRead } from './api/types';

const session: AdminSession = {
  accessToken: 'access-token',
  refreshToken: 'refresh-token',
  user: {
    id: 'user-id',
    username: 'admin',
    full_name: '内容管理员',
    clearance_level: 30,
    is_active: true,
    roles: ['admin'],
    permissions: ['brief:read', 'brief:write', 'brief:publish'],
  },
};

const publishedBrief = {
  id: 'brief-id',
  title: 'A股盘前早会报告',
  brief_date: '2026-08-19',
  summary: '先看组合风险，再验证市场广度。',
  payload: {
    summary: '先看组合风险，再验证市场广度。',
    highlights: ['指数稳定不等于赚钱效应修复'],
    sections: [{ name: '今日验证', items: ['09:40 检查科技广度与成交'] }],
  },
  classification: 'internal',
  classification_level: 10,
  status: 'published',
  version: 1,
  author_id: 'user-id',
  reviewer_id: null,
  publisher_id: 'user-id',
  archived_by: null,
  review_requested_at: null,
  published_at: '2026-08-19T06:02:00Z',
  archived_at: null,
  review_notes: null,
  archive_reason: null,
  created_at: '2026-08-19T06:02:00Z',
  updated_at: '2026-08-19T06:02:00Z',
} satisfies BriefRead;

const api = vi.hoisted(() => ({
  getSession: vi.fn(),
  listBriefs: vi.fn(),
  login: vi.fn(),
  logout: vi.fn(),
  uploadBrief: vi.fn(),
}));

vi.mock('./api/client', () => ({ createApiClient: () => api }));

describe('App', () => {
  beforeEach(() => {
    vi.resetAllMocks();
    api.getSession.mockReturnValue(session);
    api.listBriefs.mockResolvedValue({ items: [], page: 1, page_size: 20, total: 0 });
    api.uploadBrief.mockResolvedValue(publishedBrief);
  });

  it('uploads a dropped html file and refreshes the published preview', async () => {
    const App = (await import('./App.vue')).default;
    const wrapper = mount(App);
    await flushPromises();
    const file = new File(['<html>日报</html>'], '2026-08-19.html', { type: 'text/html' });

    await wrapper.get('[data-testid="dropzone"]').trigger('drop', {
      dataTransfer: { files: [file] },
    });
    await flushPromises();

    expect(api.uploadBrief).toHaveBeenCalledWith(file);
    expect(wrapper.text()).toContain('发布成功');
    expect(wrapper.text()).toContain('后端内容已更新');
    expect(wrapper.text()).toContain('A股盘前早会报告');
    expect(wrapper.text()).not.toContain('APP 已可读取');
    expect(wrapper.text()).not.toContain('送审');
  });
});
