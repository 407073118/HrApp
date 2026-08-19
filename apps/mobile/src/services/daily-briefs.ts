import { morningBriefs } from '@/src/data/morning-brief';
import type { DailyBriefReport } from '@/src/types/daily-brief';

export function getDailyBriefById(reportId: string): DailyBriefReport | undefined {
  return morningBriefs.find((report) => report.id === reportId);
}
