export type TimelineStatus = 'published' | 'scheduled' | 'live';

export type DailyTimelineEvent = {
  id: string;
  time: string;
  title: string;
  status: TimelineStatus;
  statusLabel: string;
  summary?: string;
  reportId?: string;
  metrics?: string;
};

export type BriefDecision = {
  id: string;
  title: string;
  summary: string;
  signal: 'risk' | 'watch' | 'neutral';
};

export type BriefThirtySecondSummary = {
  id: string;
  title: string;
  detail: string;
};

export type BriefDelta = {
  id: string;
  title: string;
  yesterday: string;
  today: string;
  implication: string;
};

export type VerificationStatus = 'pending' | 'confirmed' | 'falsified';

export type VerificationChecklistItem = {
  id: string;
  label: string;
  detail: string;
  status: VerificationStatus;
};

export type FalsificationSignal = {
  id: string;
  title: string;
  trigger: string;
  action: string;
};

export type MarketScenario = {
  name: string;
  probability: string;
  trigger: string;
  interpretation: string;
  focus: string;
};

export type HoldingScan = {
  code: string;
  name: string;
  assetType: '股票' | '可转债';
  dailyChange: string;
  fiveDayChange: string;
  twentyDayChange: string;
  risk: '高' | '中' | '关注';
  conclusion: string;
};

export type BriefMarketMetric = {
  label: string;
  value: string;
  change: string;
  direction: 'up' | 'down' | 'flat';
  context: string;
};

export type EvidenceBoundary = {
  label: string;
  state: 'ready' | 'degraded';
  detail: string;
};

export type DailyBriefReport = {
  id: string;
  title: string;
  date: string;
  publishedAt: string;
  cutoffAt: string;
  status: 'ready' | 'degraded';
  statusLabel: string;
  lede: string;
  marketState: string;
  readingMinutes: number;
  sectionCount: number;
  thirtySecondSummary: BriefThirtySecondSummary[];
  changesSinceYesterday: BriefDelta[];
  decisions: BriefDecision[];
  openingChecklist: string[];
  verificationChecklist: VerificationChecklistItem[];
  falsificationSignals: FalsificationSignal[];
  scenarios: MarketScenario[];
  marketMetrics: BriefMarketMetric[];
  holdings: HoldingScan[];
  evidence: EvidenceBoundary[];
};
