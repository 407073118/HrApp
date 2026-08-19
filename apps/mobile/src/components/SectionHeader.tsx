import { StyleSheet, Text, View } from 'react-native';

import { palette, spacing, typography } from '@/src/theme/tokens';

type SectionHeaderProps = {
  title: string;
  eyebrow?: string;
  trailing?: string;
};

export function SectionHeader({ title, eyebrow, trailing }: SectionHeaderProps) {
  return (
    <View style={styles.container}>
      <View>
        {eyebrow ? <Text style={styles.eyebrow}>{eyebrow}</Text> : null}
        <Text style={styles.title}>{title}</Text>
      </View>
      {trailing ? <Text style={styles.trailing}>{trailing}</Text> : null}
    </View>
  );
}

const styles = StyleSheet.create({
  container: {
    alignItems: 'flex-end',
    flexDirection: 'row',
    justifyContent: 'space-between',
  },
  eyebrow: {
    color: palette.gold,
    fontSize: typography.micro,
    fontWeight: '700',
    letterSpacing: 1.4,
    marginBottom: spacing.sm,
  },
  title: {
    color: palette.paper,
    fontSize: typography.heading,
    fontWeight: '700',
  },
  trailing: {
    color: palette.muted,
    fontSize: typography.meta,
  },
});
