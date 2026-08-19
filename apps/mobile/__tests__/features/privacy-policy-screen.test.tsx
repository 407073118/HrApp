import { fireEvent, render, screen } from '@testing-library/react-native';

import { PrivacyPolicyScreen } from '@/src/features/legal/PrivacyPolicyScreen';

describe('PrivacyPolicyScreen', () => {
  it('states the no-account and no-data-collection behavior of the first release', () => {
    const onBack = jest.fn();
    render(<PrivacyPolicyScreen onBack={onBack} />);

    expect(screen.getByText('隐私政策')).toBeOnTheScreen();
    expect(screen.getByText('本版本不要求注册或登录。')).toBeOnTheScreen();
    expect(screen.getByText('本版本不向合润服务器上传用户输入。')).toBeOnTheScreen();

    fireEvent.press(screen.getByLabelText('返回'));
    expect(onBack).toHaveBeenCalledTimes(1);
  });
});
