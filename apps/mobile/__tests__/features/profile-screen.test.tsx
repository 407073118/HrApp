import { fireEvent, render, screen } from '@testing-library/react-native';

import { ProfileScreen } from '@/src/features/profile/ProfileScreen';

describe('ProfileScreen', () => {
  it('shows honest offline release information and opens privacy details', () => {
    const onOpenPrivacy = jest.fn();
    render(<ProfileScreen onOpenPrivacy={onOpenPrivacy} />);

    expect(screen.getByText('合润投研')).toBeOnTheScreen();
    expect(screen.getByText('本地只读内容')).toBeOnTheScreen();
    expect(screen.queryByText('研究员 01')).not.toBeOnTheScreen();
    expect(screen.queryByText('生物识别已开启')).not.toBeOnTheScreen();

    fireEvent.press(screen.getByRole('button', { name: '查看隐私说明' }));
    expect(onOpenPrivacy).toHaveBeenCalledTimes(1);
  });
});
