import { morningBriefs, todayResearchTimeline } from '@/src/data/morning-brief';
import { researchReports } from '@/src/data/mock-data';
import type {
  DecisionDashboard,
  DecisionImpact,
  DecisionVerificationTask,
  RelatedResearchItem,
} from '@/src/types/decision-dashboard';

const focusWatchwords = ['广度先于指数', '科技去拥挤', '信用只做验证'];

const portfolioImpacts: DecisionImpact[] = [
  {
    id: 'technology-crowded',
    title: '科技拥挤仓位先防回撤',
    detail: 'AI 硬件与高位成长先看缩量止跌，不在开盘前用指数稳定替代个股修复。',
    tone: 'risk',
    importance: '高影响',
    timing: '开盘前',
  },
  {
    id: 'credit-validation',
    title: '信用扩张链路只做跟踪不抢跑',
    detail: '票据利率、财政支出、企业中长贷要出现连续验证，再考虑提高风险偏好。',
    tone: 'watch',
    importance: '中影响',
    timing: '10:00前',
  },
  {
    id: 'holding-priority',
    title: '持仓核对优先于主题判断',
    detail: '先把 10 个实际持仓和转债风险点看清，再决定是否放大到行业结论。',
    tone: 'confirm',
    importance: '高影响',
    timing: '09:25',
  },
];

const verificationTasks: DecisionVerificationTask[] = [
  {
    id: 'holdings-check',
    time: '09:25',
    title: '09:25 只看实际持仓',
    detail: '优先核对中船特气、岱美转债、*ST航图，盘中传闻不替代公告。',
    state: 'pending',
  },
  {
    id: 'breadth-check',
    time: '09:40',
    title: '09:40 看科技广度与成交',
    detail: '半导体、通信、元件至少两项同步改善，才算板块修复。',
    state: 'pending',
  },
  {
    id: 'index-misread',
    time: '10:00',
    title: '10:00 防止把指数稳定误读成修复',
    detail: '若上涨家数仍偏少、成交转弱，继续按存量轮动处理。',
    state: 'pending',
  },
  {
    id: 'macro-risk',
    time: '14:30',
    title: '14:30 回看油价与利率压制',
    detail: 'Brent 和长端利率若继续上行，高估值成长的估值压力还没结束。',
    state: 'pending',
  },
];

const relatedReports: RelatedResearchItem[] = [
  {
    report: researchReports.find((report) => report.id === 'macro-liquidity')!,
    relevance: '解释信用扩张为什么只能先验证，不能提前外推成风险偏好切换。',
  },
  {
    report: researchReports.find((report) => report.id === 'semiconductor-cycle')!,
    relevance: '用库存和设备订单校验科技回撤是去拥挤，还是景气证伪。',
  },
  {
    report: researchReports.find((report) => report.id === 'allocation-august')!,
    relevance: '把今天的盘前判断放回组合仓位和回撤控制框架里。',
  },
];

export const decisionDashboard: DecisionDashboard = {
  focus: {
    title: '指数稳定不代表赚钱效应修复',
    summary:
      '科技拥挤是否继续扩散、信用线索能否提高胜率。只有广度、成交、资金同步修复，指数稳定才有意义。',
    updatedAt: morningBriefs[0].publishedAt,
    priority: '高优先',
    verificationWindow: '09:25—10:00',
    state: '待验证',
    watchwords: focusWatchwords,
  },
  portfolioImpacts,
  verificationTasks,
  timeline: todayResearchTimeline,
  relatedReports,
};

export function buildMainFocusChatContext(tasks: DecisionVerificationTask[]): string {
  const taskSummaries = tasks.map((task) =>
    `${task.title}（${task.state === 'confirmed' ? '已确认' : '待验证'}）`,
  );

  return [
    `今日主矛盾：${decisionDashboard.focus.title}`,
    `摘要：${decisionDashboard.focus.summary}`,
    `组合影响：${portfolioImpacts.map((item) => item.title).join('；')}`,
    `验证任务：${taskSummaries.join('；')}`,
    `追问方向：如果上午只允许跟踪最关键的两件事，应该如何排序并解释原因？`,
  ].join('\n');
}
