import type { BriefItem, MarketSignal, ResearchReport } from '@/src/types/research';

export const marketSignals: MarketSignal[] = [
  { label: '沪深 300', value: '4,286.41', change: '+0.62%', trend: 'up' },
  { label: '恒生科技', value: '5,874.20', change: '-0.31%', trend: 'down' },
  { label: '十年国债', value: '1.91%', change: '+1.8bp', trend: 'flat' },
];

export const dailyBriefs: BriefItem[] = [
  {
    id: 'brief-1',
    time: '08:30',
    title: '政策预期升温，风险偏好边际回暖',
    detail: '关注增量政策落地节奏，组合维持均衡，科技成长仓位暂不追高。',
    priority: '重点',
  },
  {
    id: 'brief-2',
    time: '10:15',
    title: '电子产业链库存继续改善',
    detail: '上游价格企稳，下游补库仍偏结构性，重点跟踪算力与先进封装。',
    priority: '重点',
  },
  {
    id: 'brief-3',
    time: '13:40',
    title: '消费渠道周频数据更新',
    detail: '高端消费环比改善，大众品需求稳定，暂未观察到全面提价信号。',
    priority: '常规',
  },
];

export const researchReports: ResearchReport[] = [
  {
    id: 'semiconductor-cycle',
    title: '半导体周期拐点跟踪：库存、价格与资本开支',
    category: '行业深度',
    sector: '科技',
    author: '林知远',
    publishedAt: '2026-08-19T07:30:00+08:00',
    readMinutes: 12,
    summary: '从库存水位、晶圆价格和设备订单交叉验证行业复苏斜率，结构机会优于全面反转。',
    keyPoints: [
      '渠道库存进入健康区间，但模拟芯片去库仍慢于预期。',
      '先进制程利用率领先修复，成熟制程价格弹性有限。',
      '资本开支向算力和先进封装集中，设备链景气分化。',
    ],
    tags: ['半导体', '周期', '先进封装'],
    accessLevel: '内部',
  },
  {
    id: 'macro-liquidity',
    title: '流动性观察：信用扩张的三个验证指标',
    category: '宏观研究',
    sector: '宏观',
    author: '顾闻',
    publishedAt: '2026-08-19T06:50:00+08:00',
    readMinutes: 10,
    summary: '以票据利率、企业中长贷和财政支出拆解信用脉冲，判断风险资产定价窗口。',
    keyPoints: [
      '短端流动性保持合理充裕。',
      '企业中长贷改善需要连续两个月确认。',
      '财政支出节奏是三季度信用扩张的关键变量。',
    ],
    tags: ['流动性', '信用', '宏观'],
    accessLevel: '核心',
  },
  {
    id: 'consumer-weekly',
    title: '消费板块周度观察：渠道动销与估值修复',
    category: '策略观点',
    sector: '消费',
    author: '周弈',
    publishedAt: '2026-08-18T18:00:00+08:00',
    readMinutes: 8,
    summary: '高频渠道数据温和改善，估值修复仍需盈利预期配合，关注现金流质量。',
    keyPoints: [
      '高端消费环比改善但区域分化明显。',
      '大众品成本红利进入利润表兑现阶段。',
      '估值修复优先选择自由现金流稳定标的。',
    ],
    tags: ['消费', '渠道', '估值'],
    accessLevel: '内部',
  },
  {
    id: 'robotics-company',
    title: '人形机器人产业跟踪：量产节奏与供应链卡位',
    category: '公司跟踪',
    sector: '高端制造',
    author: '许墨',
    publishedAt: '2026-08-18T14:20:00+08:00',
    readMinutes: 15,
    summary: '拆解头部厂商量产目标与核心零部件验证进展，评估订单兑现的领先指标。',
    keyPoints: [
      '量产瓶颈从本体设计转向供应链一致性。',
      '丝杠和灵巧手仍是成本下降的核心环节。',
      '真实订单和扩产投入比发布会目标更具验证力。',
    ],
    tags: ['机器人', '供应链', '量产'],
    accessLevel: '核心',
  },
  {
    id: 'allocation-august',
    title: '八月资产配置：在赔率与胜率之间保持耐心',
    category: '策略观点',
    sector: '多资产',
    author: '投委会',
    publishedAt: '2026-08-17T20:00:00+08:00',
    readMinutes: 18,
    summary: '权益保持中性仓位，以质量成长和稳定现金流为主线，保留利率债久期保护。',
    keyPoints: [
      '权益风险溢价处于中性区间。',
      '成长风格需要盈利上修接力。',
      '组合尾部保护仍有配置价值。',
    ],
    tags: ['资产配置', '投委会', '组合'],
    accessLevel: '核心',
  },
];
