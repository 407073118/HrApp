import type { ChatMessage } from '@/src/types/research';

type ChatReplyOptions = {
  now?: Date;
};

export async function createChatReply(
  question: string,
  options: ChatReplyOptions = {},
): Promise<ChatMessage> {
  const normalizedQuestion = question.trim();
  const now = options.now ?? new Date();

  if (!normalizedQuestion) {
    throw new Error('请输入研究问题');
  }

  if (/半导体|芯片|库存/.test(normalizedQuestion)) {
    return {
      id: `assistant-${now.getTime()}`,
      role: 'assistant',
      content:
        '当前判断是结构性复苏，而非全面反转。渠道库存已进入健康区间，先进制程利用率率先修复；模拟芯片去库和成熟制程价格仍偏弱。策略上更适合围绕算力、先进封装与确定性订单做筛选。',
      createdAt: now.toISOString(),
      citations: [
        {
          reportId: 'semiconductor-cycle',
          title: '半导体周期拐点跟踪：库存、价格与资本开支',
          section: '核心结论',
        },
      ],
    };
  }

  if (/流动性|信用|利率|宏观/.test(normalizedQuestion)) {
    return {
      id: `assistant-${now.getTime()}`,
      role: 'assistant',
      content:
        '流动性仍处于合理充裕区间，但信用扩张尚需连续数据确认。建议同时观察票据利率、企业中长贷与财政支出，避免只依据单一总量指标判断风险偏好。',
      createdAt: now.toISOString(),
      citations: [
        {
          reportId: 'macro-liquidity',
          title: '流动性观察：信用扩张的三个验证指标',
          section: '指标框架',
        },
      ],
    };
  }

  return {
    id: `assistant-${now.getTime()}`,
    role: 'assistant',
    content:
      '基于当前内置研究样本，建议先明确观察周期、资产范围和希望验证的假设。我可以继续从样本策略、行业深度和公司跟踪中整理证据。',
    createdAt: now.toISOString(),
    citations: [
      {
        reportId: 'allocation-august',
        title: '八月资产配置：在赔率与胜率之间保持耐心',
        section: '组合建议',
      },
    ],
  };
}
