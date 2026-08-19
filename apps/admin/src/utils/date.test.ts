import { describe, expect, it } from 'vitest';

import { formatBackendTime } from './date';

describe('formatBackendTime', () => {
  it('treats sqlite timestamps without an offset as utc', () => {
    expect(formatBackendTime('2026-08-19T10:00:43.493892')).toBe('08/19 18:00');
  });
});
