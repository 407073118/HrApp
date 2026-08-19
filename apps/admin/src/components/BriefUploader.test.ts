import { mount } from '@vue/test-utils';
import { describe, expect, it } from 'vitest';

import BriefUploader from './BriefUploader.vue';

describe('BriefUploader', () => {
  it('emits a selected html file immediately', async () => {
    const wrapper = mount(BriefUploader, { props: { uploading: false } });
    const file = new File(['<html><body>日报</body></html>'], '2026-08-19.html', {
      type: 'text/html',
    });

    await wrapper.get('[data-testid="dropzone"]').trigger('drop', {
      dataTransfer: { files: [file] },
    });

    expect(wrapper.emitted('file-selected')?.[0]).toEqual([file]);
    expect(wrapper.text()).toContain('正在发布 2026-08-19.html');
  });

  it('rejects non-html files before calling the backend', async () => {
    const wrapper = mount(BriefUploader, { props: { uploading: false } });
    const file = new File(['pdf'], 'report.pdf', { type: 'application/pdf' });

    await wrapper.get('[data-testid="dropzone"]').trigger('drop', {
      dataTransfer: { files: [file] },
    });

    expect(wrapper.emitted('file-selected')).toBeUndefined();
    expect(wrapper.text()).toContain('只支持 .html 或 .htm 日报');
  });
});
