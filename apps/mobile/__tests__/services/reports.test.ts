import { filterReports, getReportById } from '@/src/services/reports';
import type { ResearchReport } from '@/src/types/research';

const reports: ResearchReport[] = [
  {
    id: 'semiconductor-cycle',
    title: '半导体周期拐点跟踪',
    category: '行业深度',
    sector: '科技',
    author: '林知远',
    publishedAt: '2026-08-19T07:30:00+08:00',
    readMinutes: 12,
    summary: '从库存、价格与资本开支验证复苏斜率。',
    keyPoints: ['库存进入健康区间'],
    tags: ['半导体', '周期'],
    accessLevel: '内部',
  },
  {
    id: 'consumer-weekly',
    title: '消费板块周度观察',
    category: '策略观点',
    sector: '消费',
    author: '周弈',
    publishedAt: '2026-08-18T18:00:00+08:00',
    readMinutes: 8,
    summary: '跟踪渠道动销与估值修复。',
    keyPoints: ['高端消费环比改善'],
    tags: ['消费', '渠道'],
    accessLevel: '内部',
  },
];

describe('filterReports', () => {
  it('matches title, author, sector, and tags without case sensitivity', () => {
    expect(filterReports(reports, { query: '半导体', category: '全部' })).toHaveLength(1);
    expect(filterReports(reports, { query: '周弈', category: '全部' })[0]?.id).toBe(
      'consumer-weekly',
    );
    expect(filterReports(reports, { query: '科技', category: '全部' })[0]?.id).toBe(
      'semiconductor-cycle',
    );
    expect(filterReports(reports, { query: '渠道', category: '全部' })[0]?.id).toBe(
      'consumer-weekly',
    );
  });

  it('narrows results by category', () => {
    expect(filterReports(reports, { query: '', category: '行业深度' })).toEqual([
      reports[0],
    ]);
  });

  it('combines query and category filters', () => {
    expect(filterReports(reports, { query: '消费', category: '行业深度' })).toEqual([]);
  });
});

describe('getReportById', () => {
  it('returns the matching report and leaves unknown ids unresolved', () => {
    expect(getReportById(reports, 'consumer-weekly')).toBe(reports[1]);
    expect(getReportById(reports, 'missing')).toBeUndefined();
  });
});
