import { flushPromises, mount } from '@vue/test-utils';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { createMemoryHistory, createRouter } from 'vue-router';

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
  source_filename: '2026-08-19_A股盘前早会报告.html',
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
  downloadBriefSource: vi.fn(),
  getSession: vi.fn(),
  listAdminBriefs: vi.fn(),
  listBriefs: vi.fn(),
  login: vi.fn(),
  logout: vi.fn(),
  uploadBrief: vi.fn(),
}));

vi.mock('./api/client', async (importOriginal) => {
  const actual = await importOriginal<typeof import('./api/client')>();
  return { ...actual, createApiClient: () => api };
});

describe('App', () => {
  beforeEach(() => {
    vi.resetAllMocks();
    api.getSession.mockReturnValue(session);
    api.listAdminBriefs.mockResolvedValue({
      items: [publishedBrief],
      page: 1,
      page_size: 20,
      total: 1,
    });
    api.downloadBriefSource.mockResolvedValue(undefined);
    api.uploadBrief.mockResolvedValue(publishedBrief);
  });

  async function mountAdminApp(initialPath = '/briefs') {
    const App = (await import('./App.vue')).default;
    const router = createRouter({
      history: createMemoryHistory(),
      routes: [
        { path: '/briefs', component: { template: '<div />' } },
        { path: '/briefs/upload', component: { template: '<div />' } },
      ],
    });
    await router.push(initialPath);
    await router.isReady();
    const wrapper = mount(App, {
      global: {
        plugins: [router],
      },
    });
    await flushPromises();
    return { router, wrapper };
  }

  it('keeps the list as the primary workspace and moves upload to a dedicated route', async () => {
    const { router, wrapper } = await mountAdminApp('/briefs');

    expect(api.listAdminBriefs).toHaveBeenCalled();
    expect(wrapper.text()).toContain('日报列表');
    expect(wrapper.get('[data-testid="open-upload"]').text()).toContain('上传日报');
    expect(wrapper.find('[data-testid="dropzone"]').exists()).toBe(false);
    expect(wrapper.text()).toContain('A股盘前早会报告');
    expect(wrapper.text()).not.toContain('后台入口');
    expect(wrapper.text()).not.toContain('避免信息和动作耦合');

    await router.push('/briefs/upload');
    await flushPromises();

    expect(wrapper.text()).toContain('上传日报');
    expect(wrapper.find('[data-testid="dropzone"]').exists()).toBe(true);
  });

  it('uploads from the dedicated page and returns to the list with a success banner', async () => {
    const { router, wrapper } = await mountAdminApp('/briefs/upload');
    const file = new File(['<html>日报</html>'], '2026-08-19.html', { type: 'text/html' });

    await wrapper.get('[data-testid="dropzone"]').trigger('drop', {
      dataTransfer: { files: [file] },
    });
    await flushPromises();

    expect(api.uploadBrief).toHaveBeenCalledWith(file);
    expect(router.currentRoute.value.path).toBe('/briefs');
    expect(wrapper.text()).toContain('发布成功');
    expect(wrapper.text()).toContain('后端内容已更新');
    expect(wrapper.text()).toContain('A股盘前早会报告');
    expect(wrapper.text()).not.toContain('APP 已可读取');
    expect(wrapper.text()).not.toContain('送审');
  });

  it('requests another page when the table pager emits a page change', async () => {
    api.listAdminBriefs
      .mockResolvedValueOnce({
        items: [publishedBrief],
        page: 1,
        page_size: 1,
        total: 2,
      })
      .mockResolvedValueOnce({
        items: [{ ...publishedBrief, id: 'brief-id-2', title: '第二页日报' }],
        page: 2,
        page_size: 1,
        total: 2,
      });

    const { wrapper } = await mountAdminApp('/briefs');

    await wrapper.get('[data-testid="page-next"]').trigger('click');
    await flushPromises();

    expect(api.listAdminBriefs).toHaveBeenNthCalledWith(1, expect.objectContaining({ page: 1 }));
    expect(api.listAdminBriefs).toHaveBeenNthCalledWith(2, expect.objectContaining({ page: 2 }));
    expect(wrapper.text()).toContain('第二页日报');
  });

  it('downloads the selected source html from the details area', async () => {
    const { wrapper } = await mountAdminApp('/briefs');

    await wrapper.get('[data-testid="download-source"]').trigger('click');

    expect(api.downloadBriefSource).toHaveBeenCalledWith(
      'brief-id',
      '2026-08-19_A股盘前早会报告.html',
    );
  });

  it('hides the download action when the selected brief has no source file', async () => {
    api.listAdminBriefs.mockResolvedValueOnce({
      items: [{ ...publishedBrief, id: 'brief-no-source', source_filename: null }],
      page: 1,
      page_size: 20,
      total: 1,
    });

    const { wrapper } = await mountAdminApp('/briefs');

    expect(wrapper.find('[data-testid="download-source"]').exists()).toBe(false);
  });
});
