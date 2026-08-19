import { fireEvent, render, screen } from '@testing-library/react-native';

import { DailyBriefDetailScreen } from '@/src/features/briefs/DailyBriefDetailScreen';

describe('DailyBriefDetailScreen', () => {
  it('presents the morning report in a decision-first reading order', () => {
    render(<DailyBriefDetailScreen reportId="2026-08-19-morning" />);

    const layoutText = JSON.stringify(screen.toJSON());

    expect(screen.getByText('A股盘前早会报告')).toBeOnTheScreen();
    expect(screen.getByText('30秒摘要')).toBeOnTheScreen();
    expect(screen.getByText('较昨日变化')).toBeOnTheScreen();
    expect(screen.getByText('今日如何验证')).toBeOnTheScreen();
    expect(screen.getByText('今天如何证伪')).toBeOnTheScreen();
    expect(screen.getByText('部分数据降级')).toBeOnTheScreen();
    expect(screen.getByText('盘前决策总览')).toBeOnTheScreen();
    expect(screen.getByText('持仓影响')).toBeOnTheScreen();
    expect(screen.getByText('今日市场情景')).toBeOnTheScreen();
    expect(screen.getByText('数据边界与证据链')).toBeOnTheScreen();
    expect(screen.getByText('市场快照')).toBeOnTheScreen();
    expect(screen.getByText('基准：高低切延续、指数震荡')).toBeOnTheScreen();
    expect(screen.getByText('中船特气')).toBeOnTheScreen();

    expect(layoutText.indexOf('30秒摘要')).toBeLessThan(layoutText.indexOf('较昨日变化'));
    expect(layoutText.indexOf('较昨日变化')).toBeLessThan(layoutText.indexOf('盘前决策总览'));
    expect(layoutText.indexOf('盘前决策总览')).toBeLessThan(layoutText.indexOf('今日如何验证'));
    expect(layoutText.indexOf('今日如何验证')).toBeLessThan(layoutText.indexOf('今天如何证伪'));
    expect(layoutText.indexOf('今天如何证伪')).toBeLessThan(layoutText.indexOf('持仓影响'));
    expect(layoutText.indexOf('持仓影响')).toBeLessThan(layoutText.indexOf('今日市场情景'));
    expect(layoutText.indexOf('数据边界与证据链')).toBeLessThan(layoutText.indexOf('市场快照'));
  });

  it('cycles verification items through pending, confirmed, and falsified states', () => {
    render(<DailyBriefDetailScreen reportId="2026-08-19-morning" />);

    const toggle = screen.getByRole('button', { name: '验证项 半导体与通信的上涨家数、成交额和资金回流是否同步改善 当前状态 待验证' });

    fireEvent.press(toggle);
    expect(
      screen.getByRole('button', { name: '验证项 半导体与通信的上涨家数、成交额和资金回流是否同步改善 当前状态 已确认' }),
    ).toBeOnTheScreen();

    fireEvent.press(screen.getByRole('button', { name: '验证项 半导体与通信的上涨家数、成交额和资金回流是否同步改善 当前状态 已确认' }));
    expect(
      screen.getByRole('button', { name: '验证项 半导体与通信的上涨家数、成交额和资金回流是否同步改善 当前状态 已证伪' }),
    ).toBeOnTheScreen();

    fireEvent.press(screen.getByRole('button', { name: '验证项 半导体与通信的上涨家数、成交额和资金回流是否同步改善 当前状态 已证伪' }));
    expect(
      screen.getByRole('button', { name: '验证项 半导体与通信的上涨家数、成交额和资金回流是否同步改善 当前状态 待验证' }),
    ).toBeOnTheScreen();
  });

  it('passes brief context into the ask-ai callback', () => {
    const onAskAI = jest.fn();

    render(<DailyBriefDetailScreen onAskAI={onAskAI} reportId="2026-08-19-morning" />);

    fireEvent.press(screen.getByRole('button', { name: '基于本报告追问' }));

    expect(onAskAI).toHaveBeenCalledWith({
      chatContext: expect.stringContaining('盘前早报：A股盘前早会报告'),
      reportDate: '2026.08.19',
      reportId: '2026-08-19-morning',
      reportTitle: 'A股盘前早会报告',
    });
  });
});
