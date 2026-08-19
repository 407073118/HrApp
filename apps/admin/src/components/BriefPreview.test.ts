import { mount } from '@vue/test-utils';
import { describe, expect, it } from 'vitest';

import type { BriefRead } from '../api/types';
import BriefPreview from './BriefPreview.vue';

const brief = {
  id: 'brief-id',
  title: 'A股盘前早会报告',
  brief_date: '2026-08-19',
  summary: '先看组合风险，再验证市场广度。',
  payload: {
    summary: '先看组合风险，再验证市场广度。',
    highlights: ['指数稳定不等于赚钱效应修复'],
    sections: [
      { name: '今日验证', items: ['09:40 检查科技广度与成交', '10:00 检查资金持续性'] },
    ],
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

describe('BriefPreview', () => {
  it('renders the structured report as a mobile reading preview', () => {
    const wrapper = mount(BriefPreview, { props: { brief } });

    expect(wrapper.text()).toContain('手机端结构预览');
    expect(wrapper.text()).toContain('先看组合风险，再验证市场广度。');
    expect(wrapper.text()).toContain('今日验证');
    expect(wrapper.text()).toContain('09:40 检查科技广度与成交');
    expect(wrapper.text()).not.toContain('审核');
  });
});
