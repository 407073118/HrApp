import { createChatReply } from '@/src/services/chat';

describe('createChatReply', () => {
  it('rejects an empty research question', async () => {
    await expect(createChatReply('   ')).rejects.toThrow('请输入研究问题');
  });

  it('returns a sourced semiconductor answer for a matching question', async () => {
    const reply = await createChatReply('半导体库存和景气现在怎么样？', {
      now: new Date('2026-08-19T09:30:00+08:00'),
    });

    expect(reply.role).toBe('assistant');
    expect(reply.content).toContain('结构性复苏');
    expect(reply.citations?.[0]).toMatchObject({
      reportId: 'semiconductor-cycle',
      section: '核心结论',
    });
  });

  it('describes fallback knowledge as an embedded sample', async () => {
    const reply = await createChatReply('其他问题');

    expect(reply.content).toContain('内置研究样本');
    expect(reply.content).not.toContain('当前内部资料');
  });
});
