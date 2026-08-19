import type { DailyTimelineEvent } from '@/src/types/daily-brief';
import type { ResearchReport } from '@/src/types/research';

export type DecisionImpactTone = 'risk' | 'watch' | 'confirm';

export type DecisionFocus = {
  title: string;
  summary: string;
  updatedAt: string;
  priority: '高优先';
  verificationWindow: string;
  state: '待验证';
  watchwords: string[];
};

export type DecisionImpact = {
  id: string;
  title: string;
  detail: string;
  tone: DecisionImpactTone;
  importance: '高影响' | '中影响';
  timing: string;
};

export type DecisionVerificationTask = {
  id: string;
  time: string;
  title: string;
  detail: string;
  state: 'pending' | 'confirmed';
};

export type RelatedResearchItem = {
  report: ResearchReport;
  relevance: string;
};

export type DecisionDashboard = {
  focus: DecisionFocus;
  portfolioImpacts: DecisionImpact[];
  verificationTasks: DecisionVerificationTask[];
  timeline: DailyTimelineEvent[];
  relatedReports: RelatedResearchItem[];
};
