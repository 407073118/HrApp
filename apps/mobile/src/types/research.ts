export type ReportCategory = '策略观点' | '行业深度' | '公司跟踪' | '宏观研究';

export type ReportFilterCategory = ReportCategory | '全部';

export type ResearchReport = {
  id: string;
  title: string;
  category: ReportCategory;
  sector: string;
  author: string;
  publishedAt: string;
  readMinutes: number;
  summary: string;
  keyPoints: string[];
  tags: string[];
  accessLevel: '内部' | '核心';
};

export type MarketSignal = {
  label: string;
  value: string;
  change: string;
  trend: 'up' | 'down' | 'flat';
};

export type BriefItem = {
  id: string;
  time: string;
  title: string;
  detail: string;
  priority: '重点' | '常规';
};

export type ChatCitation = {
  reportId: string;
  title: string;
  section: string;
};

export type ChatMessage = {
  id: string;
  role: 'assistant' | 'user';
  content: string;
  createdAt: string;
  citations?: ChatCitation[];
  status?: 'sending' | 'sent' | 'failed';
};
