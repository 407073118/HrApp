import { fireEvent, render, screen } from '@testing-library/react-native';

import { ReportsScreen } from '@/src/features/reports/ReportsScreen';

describe('ReportsScreen', () => {
  it('narrows visible research by query and category', () => {
    render(<ReportsScreen />);

    expect(screen.getByText('离线样本')).toBeOnTheScreen();
    expect(screen.queryByText('内部权限')).not.toBeOnTheScreen();

    const search = screen.getByPlaceholderText('搜索标题、作者、行业或标签');
    fireEvent.changeText(search, '机器人');

    expect(screen.getByText('人形机器人产业跟踪：量产节奏与供应链卡位')).toBeOnTheScreen();
    expect(
      screen.queryByText('半导体周期拐点跟踪：库存、价格与资本开支'),
    ).not.toBeOnTheScreen();

    fireEvent.changeText(search, '');
    fireEvent.press(screen.getByRole('button', { name: '筛选宏观研究' }));

    expect(screen.getByText('流动性观察：信用扩张的三个验证指标')).toBeOnTheScreen();
    expect(screen.getByText('共 1 篇')).toBeOnTheScreen();
  });
});
