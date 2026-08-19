import { render, screen } from '@testing-library/react-native';

import { BrandMark } from '@/src/components/BrandMark';

describe('BrandMark', () => {
  it('presents the product name and research workspace descriptor', () => {
    render(<BrandMark />);

    expect(screen.getByText('合润')).toBeOnTheScreen();
    expect(screen.getByText('INTERNAL RESEARCH')).toBeOnTheScreen();
  });
});
