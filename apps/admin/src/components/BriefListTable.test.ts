import { mount } from '@vue/test-utils';
import { describe, expect, it } from 'vitest';

import type { BriefRead } from '../api/types';
import BriefListTable from './BriefListTable.vue';

const briefs = [
  {
    id: 'published-id',
    title: 'A股盘前早会报告',
    brief_date: '2026-08-19',
    summary: '先看组合风险，再验证市场广度。',
    payload: {
      summary: '先看组合风险，再验证市场广度。',
      highlights: ['指数稳定不等于赚钱效应修复'],
      sections: [{ name: '今日验证', items: ['09:40 检查科技广度与成交'] }],
      source: {
        filename: '2026-08-19_A股盘前早会报告.html',
        sha256: '0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef',
      },
    },
    classification: 'internal',
    classification_level: 10,
    status: 'published',
    version: 2,
    author_id: 'user-id',
    reviewer_id: null,
    publisher_id: 'user-id',
    archived_by: null,
    review_requested_at: null,
    published_at: '2026-08-19T06:03:00Z',
    archived_at: null,
    review_notes: null,
    archive_reason: null,
    created_at: '2026-08-19T06:03:00Z',
    updated_at: '2026-08-19T06:03:00Z',
  },
  {
    id: 'draft-id',
    title: '临时草稿',
    brief_date: '2026-08-20',
    summary: '等待补充今日验证。',
    payload: {
      summary: '等待补充今日验证。',
      highlights: [],
      sections: [{ name: '待补充', items: ['补充盘中验证路径'] }],
    },
    classification: 'internal',
    classification_level: 10,
    status: 'draft',
    version: 1,
    author_id: 'user-id',
    reviewer_id: null,
    publisher_id: null,
    archived_by: null,
    review_requested_at: null,
    published_at: null,
    archived_at: null,
    review_notes: null,
    archive_reason: null,
    created_at: '2026-08-20T06:03:00Z',
    updated_at: '2026-08-20T06:03:00Z',
  },
  {
    id: 'reviewing-id',
    title: '盘中补充版本',
    brief_date: '2026-08-20',
    summary: '等待盘中验证补充。',
    payload: {
      summary: '等待盘中验证补充。',
      highlights: [],
      sections: [{ name: '盘中验证', items: ['补充资金持续性观察'] }],
    },
    classification: 'internal',
    classification_level: 10,
    status: 'reviewing',
    version: 3,
    author_id: 'user-id',
    reviewer_id: 'reviewer-id',
    publisher_id: null,
    archived_by: null,
    review_requested_at: '2026-08-20T07:03:00Z',
    published_at: null,
    archived_at: null,
    review_notes: null,
    archive_reason: null,
    created_at: '2026-08-20T07:03:00Z',
    updated_at: '2026-08-20T07:03:00Z',
  },
] satisfies BriefRead[];

describe('BriefListTable', () => {
  it('renders management columns and emits the selected row', async () => {
    const wrapper = mount(BriefListTable, {
      props: {
        briefs,
        highlightedId: 'published-id',
        loading: false,
        page: 1,
        pageSize: 20,
        selectedId: 'published-id',
        total: 2,
      },
    });

    expect(wrapper.text()).toContain('来源文件');
    expect(wrapper.text()).toContain('2026-08-19_A股盘前早会报告.html');
    expect(wrapper.text()).toContain('已发布');
    expect(wrapper.text()).toContain('草稿');
    expect(wrapper.get('[data-brief-row-id="published-id"]').classes()).toContain('brief-table-row');
    expect(wrapper.get('[data-brief-row-id="published-id"]').classes()).toContain('brief-table-button');
    expect(wrapper.get('[data-brief-row-id="published-id"]').classes()).toContain('is-active');
    expect(wrapper.get('[data-brief-row-id="published-id"]').classes()).toContain('is-highlighted');

    await wrapper.get('[data-brief-row-id="draft-id"]').trigger('click');

    expect(wrapper.emitted('select')?.[0]).toEqual([briefs[1]]);
  });

  it('shows pager actions and emits page-change with proper disabled states', async () => {
    const wrapper = mount(BriefListTable, {
      props: {
        briefs,
        loading: false,
        page: 2,
        pageSize: 1,
        selectedId: 'published-id',
        total: 3,
      },
    });

    const previousButton = wrapper.get('[data-testid="page-prev"]');
    const nextButton = wrapper.get('[data-testid="page-next"]');

    expect(previousButton.attributes('disabled')).toBeUndefined();
    expect(nextButton.attributes('disabled')).toBeUndefined();
    expect(wrapper.text()).toContain('处理中');

    await previousButton.trigger('click');
    await nextButton.trigger('click');

    expect(wrapper.emitted('page-change')).toEqual([[1], [3]]);
  });

  it('disables pager actions at the range edges', () => {
    const wrapper = mount(BriefListTable, {
      props: {
        briefs: [briefs[0]],
        loading: false,
        page: 1,
        pageSize: 1,
        total: 1,
      },
    });

    expect(wrapper.get('[data-testid="page-prev"]').attributes('disabled')).toBeDefined();
    expect(wrapper.get('[data-testid="page-next"]').attributes('disabled')).toBeDefined();
  });
});
