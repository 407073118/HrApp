import { StyleSheet, Text, View } from 'react-native';

import { palette, spacing, typography } from '@/src/theme/tokens';

export function BrandMark() {
  return (
    <View accessibilityRole="header" style={styles.container}>
      <View style={styles.symbol}>
        <View style={styles.symbolLine} />
        <View style={[styles.symbolLine, styles.symbolLineShort]} />
      </View>
      <View>
        <Text style={styles.name}>合润</Text>
        <Text style={styles.descriptor}>INTERNAL RESEARCH</Text>
      </View>
    </View>
  );
}

const styles = StyleSheet.create({
  container: {
    alignItems: 'center',
    flexDirection: 'row',
    gap: spacing.md,
  },
  symbol: {
    alignItems: 'flex-start',
    borderColor: palette.gold,
    borderRadius: 18,
    borderWidth: 1,
    height: 38,
    justifyContent: 'center',
    paddingHorizontal: 9,
    width: 38,
  },
  symbolLine: {
    backgroundColor: palette.gold,
    height: 1,
    width: 18,
  },
  symbolLineShort: {
    marginTop: 7,
    width: 11,
  },
  name: {
    color: palette.paper,
    fontSize: typography.heading,
    fontWeight: '700',
    letterSpacing: 3,
  },
  descriptor: {
    color: palette.gold,
    fontSize: 8,
    fontWeight: '600',
    letterSpacing: 1.45,
    marginTop: 2,
  },
});
