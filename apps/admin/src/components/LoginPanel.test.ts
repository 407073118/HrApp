import { mount } from '@vue/test-utils';
import { describe, expect, it } from 'vitest';

import LoginPanel from './LoginPanel.vue';

describe('LoginPanel', () => {
  it('submits the internal account credentials', async () => {
    const wrapper = mount(LoginPanel, { props: { loading: false } });

    await wrapper.get('input[name="username"]').setValue('admin');
    await wrapper.get('input[name="password"]').setValue('correct-password');
    await wrapper.get('form').trigger('submit');

    expect(wrapper.emitted('submit')?.[0]).toEqual([
      { username: 'admin', password: 'correct-password' },
    ]);
  });
});
