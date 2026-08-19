import { mount } from '@vue/test-utils';
import { describe, expect, it } from 'vitest';

import type { BriefRead } from '../api/types';
import BriefHistory from './BriefHistory.vue';

describe('BriefHistory', () => {
  it('shows published and replaced versions without review language', () => {
    const rows = [
      {
        id: 'new',
        title: 'A股盘前早会报告',
        brief_date: '2026-08-19',
        status: 'published',
        version: 2,
        published_at: '2026-08-19T06:03:00Z',
      },
      {
        id: 'old',
        title: 'A股盘前早会报告',
        brief_date: '2026-08-19',
        status: 'archived',
        version: 1,
        published_at: '2026-08-19T06:02:00Z',
      },
    ] as BriefRead[];

    const wrapper = mount(BriefHistory, { props: { briefs: rows, loading: false } });

    expect(wrapper.text()).toContain('已发布');
    expect(wrapper.text()).toContain('已替换');
    expect(wrapper.text()).toContain('V2');
    expect(wrapper.text()).not.toContain('待审核');
  });
});
