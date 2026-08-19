import { Ionicons } from '@expo/vector-icons';
import { Pressable, StyleSheet, Text, View } from 'react-native';

import { AppScreen } from '@/src/components/AppScreen';
import { BrandMark } from '@/src/components/BrandMark';
import { palette, radii, spacing, typography } from '@/src/theme/tokens';

type ProfileScreenProps = {
  onOpenPrivacy?: () => void;
};

export function ProfileScreen({ onOpenPrivacy }: ProfileScreenProps) {
  return (
    <AppScreen>
      <View style={styles.header}>
        <BrandMark />
        <View style={styles.releaseBadge}>
          <View style={styles.releaseDot} />
          <Text style={styles.releaseText}>iPhone 首发版</Text>
        </View>
      </View>

      <View style={styles.hero}>
        <View style={styles.appIcon}>
          <Text style={styles.appIconText}>合</Text>
        </View>
        <Text style={styles.title}>合润投研</Text>
        <Text style={styles.subtitle}>内部研究信息工具</Text>
        <View style={styles.modeBadge}>
          <Ionicons color={palette.gold} name="library-outline" size={14} />
          <Text style={styles.modeText}>本地只读内容</Text>
        </View>
      </View>

      <View style={styles.infoCard}>
        <Text style={styles.eyebrow}>FIRST RELEASE</Text>
        <Text style={styles.cardTitle}>首版说明</Text>
        <Text style={styles.cardBody}>
          当前版本不要求注册或登录，展示经整理的非敏感研究样本，用于内部评审与产品验证。
        </Text>
        <View style={styles.metricRow}>
          <View style={styles.metric}>
            <Ionicons color={palette.positive} name="cloud-offline-outline" size={20} />
            <Text style={styles.metricTitle}>无账号</Text>
            <Text style={styles.metricDetail}>不收集身份信息</Text>
          </View>
          <View style={[styles.metric, styles.metricBorder]}>
            <Ionicons color={palette.positive} name="phone-portrait-outline" size={20} />
            <Text style={styles.metricTitle}>本地处理</Text>
            <Text style={styles.metricDetail}>输入不上传服务器</Text>
          </View>
        </View>
      </View>

      <View style={styles.section}>
        <Text style={styles.sectionTitle}>应用信息</Text>
        <Pressable
          accessibilityLabel="查看隐私说明"
          accessibilityRole="button"
          onPress={onOpenPrivacy}
          style={({ pressed }) => [styles.row, pressed && styles.pressed]}>
          <View style={styles.rowIcon}>
            <Ionicons color={palette.goldSoft} name="shield-checkmark-outline" size={18} />
          </View>
          <View style={styles.rowCopy}>
            <Text style={styles.rowTitle}>隐私政策</Text>
            <Text style={styles.rowDetail}>查看数据收集、存储与使用说明</Text>
          </View>
          <Ionicons color={palette.muted} name="chevron-forward" size={16} />
        </Pressable>

        <View style={styles.row}>
          <View style={styles.rowIcon}>
            <Ionicons color={palette.goldSoft} name="information-circle-outline" size={18} />
          </View>
          <View style={styles.rowCopy}>
            <Text style={styles.rowTitle}>版本</Text>
            <Text style={styles.rowDetail}>1.0.0 (1)</Text>
          </View>
        </View>
      </View>

      <View style={styles.notice}>
        <Ionicons color={palette.muted} name="warning-outline" size={18} />
        <Text style={styles.noticeText}>
          内容仅用于研究方法和产品流程展示，不构成投资建议、交易指令或收益承诺。
        </Text>
      </View>
    </AppScreen>
  );
}

const styles = StyleSheet.create({
  appIcon: { alignItems: 'center', backgroundColor: palette.inkSoft, borderColor: palette.gold, borderRadius: radii.lg, borderWidth: 1, height: 78, justifyContent: 'center', width: 78 },
  appIconText: { color: palette.gold, fontSize: 30, fontWeight: '800' },
  cardBody: { color: palette.mist, fontSize: 13, lineHeight: 21, marginTop: spacing.md },
  cardTitle: { color: palette.paper, fontSize: typography.heading, fontWeight: '700', marginTop: spacing.sm },
  eyebrow: { color: palette.gold, fontSize: typography.micro, fontWeight: '700', letterSpacing: 1.4 },
  header: { alignItems: 'center', flexDirection: 'row', justifyContent: 'space-between', paddingTop: spacing.sm },
  hero: { alignItems: 'center', marginTop: spacing.xxxl },
  infoCard: { backgroundColor: palette.inkElevated, borderColor: palette.line, borderRadius: radii.md, borderWidth: 1, marginTop: spacing.xxxl, padding: spacing.xl },
  metric: { flex: 1 },
  metricBorder: { borderLeftColor: palette.line, borderLeftWidth: 1, paddingLeft: spacing.xl },
  metricDetail: { color: palette.muted, fontSize: 11, lineHeight: 17, marginTop: 4 },
  metricRow: { borderTopColor: palette.line, borderTopWidth: 1, flexDirection: 'row', gap: spacing.xl, marginTop: spacing.xl, paddingTop: spacing.xl },
  metricTitle: { color: palette.paper, fontSize: 13, fontWeight: '600', marginTop: spacing.sm },
  modeBadge: { alignItems: 'center', borderColor: palette.line, borderRadius: radii.pill, borderWidth: 1, flexDirection: 'row', gap: 6, marginTop: spacing.lg, paddingHorizontal: spacing.md, paddingVertical: spacing.sm },
  modeText: { color: palette.goldSoft, fontSize: 11, fontWeight: '600' },
  notice: { alignItems: 'flex-start', borderTopColor: palette.line, borderTopWidth: 1, flexDirection: 'row', gap: spacing.md, marginTop: spacing.xxl, paddingTop: spacing.xl },
  noticeText: { color: palette.muted, flex: 1, fontSize: 11, lineHeight: 18 },
  pressed: { opacity: 0.6 },
  releaseBadge: { alignItems: 'center', flexDirection: 'row', gap: 6 },
  releaseDot: { backgroundColor: palette.positive, borderRadius: radii.pill, height: 6, width: 6 },
  releaseText: { color: palette.positive, fontSize: 10, fontWeight: '700' },
  row: { alignItems: 'center', borderTopColor: palette.line, borderTopWidth: 1, flexDirection: 'row', gap: spacing.md, minHeight: 68, paddingVertical: spacing.md },
  rowCopy: { flex: 1 },
  rowDetail: { color: palette.muted, fontSize: 11, marginTop: 4 },
  rowIcon: { alignItems: 'center', backgroundColor: palette.inkSoft, borderRadius: radii.sm, height: 36, justifyContent: 'center', width: 36 },
  rowTitle: { color: palette.paper, fontSize: 14, fontWeight: '600' },
  section: { marginTop: spacing.xxxl },
  sectionTitle: { color: palette.paper, fontSize: typography.heading, fontWeight: '700', marginBottom: spacing.md },
  subtitle: { color: palette.mist, fontSize: 13, marginTop: spacing.sm },
  title: { color: palette.paper, fontSize: typography.title, fontWeight: '700', marginTop: spacing.lg },
});
