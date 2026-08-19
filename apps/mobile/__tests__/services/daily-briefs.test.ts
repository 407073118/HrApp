import { getDailyBriefById } from '@/src/services/daily-briefs';

describe('getDailyBriefById', () => {
  it('returns the structured 2026-08-19 morning report', () => {
    const report = getDailyBriefById('2026-08-19-morning');

    expect(report?.title).toBe('A股盘前早会报告');
    expect(report?.decisions).toHaveLength(4);
    expect(report?.openingChecklist).toHaveLength(4);
    expect(report?.scenarios).toHaveLength(3);
    expect(report?.holdings).toHaveLength(10);
  });

  it('leaves unknown report ids unresolved', () => {
    expect(getDailyBriefById('missing')).toBeUndefined();
  });
});
