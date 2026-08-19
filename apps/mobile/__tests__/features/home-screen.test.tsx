import { fireEvent, render, screen } from '@testing-library/react-native';

import { HomeScreen } from '@/src/features/home/HomeScreen';

describe('HomeScreen', () => {
  it('renders the decision desk flow and supports verification plus main-focus follow-up', () => {
    let askedContext = '';

    render(
      <HomeScreen
        now={new Date('2026-08-19T09:00:00+08:00')}
        onAskMainFocus={(context: string) => {
          askedContext = context;
        }}
      />,
    );

    expect(screen.getByText('2026年8月19日 · 星期三')).toBeOnTheScreen();
    expect(screen.queryByText('今日市场')).not.toBeOnTheScreen();
    expect(screen.getByText('今日主矛盾')).toBeOnTheScreen();
    expect(screen.getByText('组合影响')).toBeOnTheScreen();
    expect(screen.getByText('今日验证')).toBeOnTheScreen();
    expect(screen.getByText('今日时间线')).toBeOnTheScreen();
    expect(screen.getByText('相关研报')).toBeOnTheScreen();
    expect(screen.getByText('指数稳定不代表赚钱效应修复')).toBeOnTheScreen();
    expect(screen.getByText('高优先')).toBeOnTheScreen();
    expect(screen.getByText('09:25—10:00')).toBeOnTheScreen();
    expect(screen.getAllByText('待验证').length).toBeGreaterThan(1);
    expect(screen.getByText('科技拥挤仓位先防回撤')).toBeOnTheScreen();
    expect(screen.getByText('高影响 · 开盘前')).toBeOnTheScreen();
    expect(screen.getByText('0/4 已确认')).toBeOnTheScreen();

    fireEvent.press(screen.getByRole('button', { name: '将 09:25 只看实际持仓 标记为已确认' }));

    expect(screen.getByText('1/4 已确认')).toBeOnTheScreen();

    fireEvent.press(screen.getByRole('button', { name: '追问主矛盾' }));

    expect(askedContext).toContain('指数稳定不代表赚钱效应修复');
    expect(askedContext).toContain('09:25 只看实际持仓');
  });

  it('opens the published morning report and related research from the decision desk', () => {
    let openedBriefId = '';
    let openedReportId = '';

    render(
      <HomeScreen
        now={new Date('2026-08-19T09:00:00+08:00')}
        onOpenBrief={(reportId) => {
          openedBriefId = reportId;
        }}
        onOpenReport={(reportId) => {
          openedReportId = reportId;
        }}
      />,
    );

    expect(screen.getByText('A股盘前早会报告')).toBeOnTheScreen();
    expect(screen.getByText('4项决策结论 · 10个持仓 · 7个章节')).toBeOnTheScreen();
    expect(screen.getByText('集合竞价观察')).toBeOnTheScreen();
    expect(screen.getByText('开盘验证')).toBeOnTheScreen();
    expect(screen.getByText('收盘复盘')).toBeOnTheScreen();
    expect(screen.getByText('流动性观察：信用扩张的三个验证指标')).toBeOnTheScreen();

    fireEvent.press(screen.getByRole('button', { name: '打开A股盘前早会报告' }));
    fireEvent.press(screen.getByRole('button', { name: '打开研报 流动性观察：信用扩张的三个验证指标' }));

    expect(openedBriefId).toBe('2026-08-19-morning');
    expect(openedReportId).toBe('macro-liquidity');
  });
});
