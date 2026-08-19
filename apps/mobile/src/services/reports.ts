import type {
  ReportFilterCategory,
  ResearchReport,
} from '@/src/types/research';

type ReportFilters = {
  query: string;
  category: ReportFilterCategory;
};

export function filterReports(
  reports: ResearchReport[],
  filters: ReportFilters,
): ResearchReport[] {
  const query = filters.query.trim().toLocaleLowerCase('zh-CN');

  return reports.filter((report) => {
    const matchesCategory =
      filters.category === '全部' || report.category === filters.category;
    const searchableText = [
      report.title,
      report.author,
      report.sector,
      report.summary,
      ...report.tags,
    ]
      .join(' ')
      .toLocaleLowerCase('zh-CN');

    return matchesCategory && (!query || searchableText.includes(query));
  });
}

export function getReportById(
  reports: ResearchReport[],
  reportId: string,
): ResearchReport | undefined {
  return reports.find((report) => report.id === reportId);
}
