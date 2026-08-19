import { useLocalSearchParams } from 'expo-router';
import { fireEvent, render, screen, waitFor } from '@testing-library/react-native';

import ChatRoute from '@/app/(tabs)/chat';
import { ChatScreen } from '@/src/features/chat/ChatScreen';
import type { ChatMessage } from '@/src/types/research';

jest.mock('expo-router', () => ({
  useLocalSearchParams: jest.fn(),
}));

const reply: ChatMessage = {
  id: 'assistant-test',
  role: 'assistant',
  content: '库存已进入健康区间，但复苏仍呈结构性。',
  createdAt: '2026-08-19T09:31:00+08:00',
  citations: [
    {
      reportId: 'semiconductor-cycle',
      title: '半导体周期拐点跟踪',
      section: '核心结论',
    },
  ],
};

describe('ChatScreen', () => {
  beforeEach(() => {
    (useLocalSearchParams as jest.Mock).mockReturnValue({});
  });

  it('adds the analyst question and sourced assistant reply to the conversation', async () => {
    render(<ChatScreen replyToMessage={async () => reply} />);

    expect(screen.getByText('离线研究样本')).toBeOnTheScreen();

    fireEvent.changeText(screen.getByPlaceholderText('询问研报、行业或组合观点…'), '半导体库存如何？');
    fireEvent.press(screen.getByLabelText('发送消息'));

    expect(screen.getByText('半导体库存如何？')).toBeOnTheScreen();
    expect(await screen.findByText('库存已进入健康区间，但复苏仍呈结构性。')).toBeOnTheScreen();
    expect(screen.getByText('半导体周期拐点跟踪')).toBeOnTheScreen();
  });

  it('shows active context prompts and falls back to generic prompts after clearing context', () => {
    render(
      <ChatScreen
        context="今日主矛盾：算力链回调是否带来二次配置窗口"
        replyToMessage={async () => reply}
      />,
    );

    expect(screen.getByText('当前上下文')).toBeOnTheScreen();
    expect(screen.getByText('今日主矛盾：算力链回调是否带来二次配置窗口')).toBeOnTheScreen();
    expect(screen.getByText('影响哪些持仓？')).toBeOnTheScreen();
    expect(screen.getByText('支持这条判断的证据是什么？')).toBeOnTheScreen();
    expect(screen.getByText('什么信号会证伪这条判断？')).toBeOnTheScreen();
    expect(screen.getByText('和昨日相比变化在哪里？')).toBeOnTheScreen();

    fireEvent.press(screen.getByLabelText('清除上下文'));

    expect(screen.queryByText('当前上下文')).not.toBeOnTheScreen();
    expect(screen.getByText('半导体库存处于什么位置？')).toBeOnTheScreen();
  });

  it('includes active context when resolving a follow-up question', async () => {
    const replyToMessage = jest.fn<Promise<ChatMessage>, [string]>(async () => reply);
    render(
      <ChatScreen
        context="今日主矛盾：科技去拥挤是否扩散"
        replyToMessage={replyToMessage}
      />,
    );

    fireEvent.press(screen.getByText('影响哪些持仓？'));
    fireEvent.press(screen.getByLabelText('发送消息'));

    await waitFor(() =>
      expect(replyToMessage).toHaveBeenCalledWith(
        expect.stringContaining('今日主矛盾：科技去拥挤是否扩散'),
      ),
    );
    expect(replyToMessage.mock.calls[0][0]).toContain('用户追问：影响哪些持仓？');
  });

  it('reads context from the chat tab route query', () => {
    (useLocalSearchParams as jest.Mock).mockReturnValue({
      context: '今日早报：A股盘前重点时间线',
    });

    render(<ChatRoute />);

    expect(screen.getByText('今日早报：A股盘前重点时间线')).toBeOnTheScreen();
    expect(screen.getByText('影响哪些持仓？')).toBeOnTheScreen();
  });
});
