import { render, screen } from '@testing-library/react-native';

import { ReportDetailScreen } from '@/src/features/reports/ReportDetailScreen';

describe('ReportDetailScreen', () => {
  it('labels the report as an offline sample instead of claiming live backend controls', () => {
    render(<ReportDetailScreen reportId="semiconductor-cycle" />);

    expect(screen.getByText('应用内置研究样本，仅用于产品演示，不构成投资建议。')).toBeOnTheScreen();
    expect(screen.queryByText('内部研究资料。转发、下载和复制权限由后端策略统一控制。')).not.toBeOnTheScreen();
  });
});
