import { Ionicons } from '@expo/vector-icons';
import { Pressable, StyleSheet, Text, View } from 'react-native';

import { AppScreen } from '@/src/components/AppScreen';
import { researchReports } from '@/src/data/mock-data';
import { getReportById } from '@/src/services/reports';
import { palette, radii, spacing, typography } from '@/src/theme/tokens';

type ReportDetailScreenProps = {
  reportId: string;
  onBack?: () => void;
};

export function ReportDetailScreen({ reportId, onBack }: ReportDetailScreenProps) {
  const report = getReportById(researchReports, reportId);

  if (!report) {
    return (
      <AppScreen contentContainerStyle={styles.missing}>
        <Ionicons color={palette.muted} name="document-text-outline" size={36} />
        <Text style={styles.missingTitle}>研报不存在</Text>
        <Pressable accessibilityRole="button" onPress={onBack} style={styles.backAction}>
          <Text style={styles.backActionText}>返回研报中心</Text>
        </Pressable>
      </AppScreen>
    );
  }

  return (
    <AppScreen>
      <View style={styles.header}>
        <Pressable accessibilityLabel="返回" accessibilityRole="button" onPress={onBack} style={styles.backButton}>
          <Ionicons color={palette.paper} name="arrow-back" size={20} />
        </Pressable>
        <Text style={styles.headerTitle}>研报详情</Text>
        <View style={styles.lockState}>
          <Ionicons color={palette.muted} name="lock-closed" size={12} />
          <Text style={styles.lockText}>{report.accessLevel}</Text>
        </View>
      </View>

      <View style={styles.hero}>
        <Text style={styles.eyebrow}>{report.category.toUpperCase()}</Text>
        <Text style={styles.title}>{report.title}</Text>
        <View style={styles.metaRow}>
          <Text style={styles.author}>{report.author}</Text>
          <Text style={styles.metaDot}>·</Text>
          <Text style={styles.meta}>{new Date(report.publishedAt).toLocaleDateString('zh-CN')}</Text>
          <Text style={styles.metaDot}>·</Text>
          <Text style={styles.meta}>{report.readMinutes} 分钟阅读</Text>
        </View>
      </View>

      <View style={styles.summaryBlock}>
        <Text style={styles.sectionLabel}>摘要</Text>
        <Text style={styles.summary}>{report.summary}</Text>
      </View>

      <View style={styles.section}>
        <Text style={styles.sectionLabel}>关键结论</Text>
        <View style={styles.keyPoints}>
          {report.keyPoints.map((point, index) => (
            <View key={point} style={styles.keyPointRow}>
              <Text style={styles.keyPointIndex}>{String(index + 1).padStart(2, '0')}</Text>
              <Text style={styles.keyPointText}>{point}</Text>
            </View>
          ))}
        </View>
      </View>

      <View style={styles.section}>
        <Text style={styles.sectionLabel}>研究标签</Text>
        <View style={styles.tags}>
          {report.tags.map((tag) => (
            <View key={tag} style={styles.tag}>
              <Text style={styles.tagText}>#{tag}</Text>
            </View>
          ))}
        </View>
      </View>

      <View style={styles.notice}>
        <Ionicons color={palette.gold} name="shield-checkmark-outline" size={18} />
        <Text style={styles.noticeText}>应用内置研究样本，仅用于产品演示，不构成投资建议。</Text>
      </View>
    </AppScreen>
  );
}

const styles = StyleSheet.create({
  author: { color: palette.goldSoft, fontSize: 12, fontWeight: '600' },
  backAction: { borderColor: palette.gold, borderRadius: radii.pill, borderWidth: 1, marginTop: spacing.xl, paddingHorizontal: spacing.lg, paddingVertical: spacing.md },
  backActionText: { color: palette.gold, fontSize: 13, fontWeight: '600' },
  backButton: { alignItems: 'center', borderColor: palette.line, borderRadius: radii.pill, borderWidth: 1, height: 36, justifyContent: 'center', width: 36 },
  eyebrow: { color: palette.gold, fontSize: typography.micro, fontWeight: '700', letterSpacing: 1.5 },
  header: { alignItems: 'center', flexDirection: 'row', justifyContent: 'space-between', paddingTop: spacing.sm },
  headerTitle: { color: palette.paper, fontSize: 14, fontWeight: '600' },
  hero: { marginTop: spacing.xxxl },
  keyPointIndex: { color: palette.gold, fontSize: typography.micro, fontWeight: '700', paddingTop: 3, width: 28 },
  keyPointRow: { borderTopColor: palette.line, borderTopWidth: 1, flexDirection: 'row', paddingVertical: spacing.lg },
  keyPoints: { marginTop: spacing.md },
  keyPointText: { color: palette.paper, flex: 1, fontSize: typography.body, lineHeight: 23 },
  lockState: { alignItems: 'center', flexDirection: 'row', gap: 4 },
  lockText: { color: palette.muted, fontSize: typography.micro },
  meta: { color: palette.muted, fontSize: 11 },
  metaDot: { color: palette.muted, fontSize: 10 },
  metaRow: { alignItems: 'center', flexDirection: 'row', flexWrap: 'wrap', gap: 6, marginTop: spacing.lg },
  missing: { alignItems: 'center', justifyContent: 'center' },
  missingTitle: { color: palette.paper, fontSize: typography.heading, fontWeight: '700', marginTop: spacing.lg },
  notice: { alignItems: 'flex-start', backgroundColor: palette.inkElevated, borderRadius: radii.md, flexDirection: 'row', gap: spacing.md, marginTop: spacing.xxxl, padding: spacing.lg },
  noticeText: { color: palette.mist, flex: 1, fontSize: 12, lineHeight: 19 },
  section: { marginTop: spacing.xxxl },
  sectionLabel: { color: palette.gold, fontSize: typography.micro, fontWeight: '700', letterSpacing: 1.4 },
  summary: { color: palette.paper, fontSize: typography.body, lineHeight: 25, marginTop: spacing.md },
  summaryBlock: { borderBottomColor: palette.line, borderTopColor: palette.line, borderBottomWidth: 1, borderTopWidth: 1, marginTop: spacing.xxl, paddingVertical: spacing.xl },
  tag: { borderColor: palette.line, borderRadius: radii.pill, borderWidth: 1, paddingHorizontal: spacing.md, paddingVertical: spacing.sm },
  tags: { flexDirection: 'row', flexWrap: 'wrap', gap: spacing.sm, marginTop: spacing.lg },
  tagText: { color: palette.mist, fontSize: 12 },
  title: { color: palette.paper, fontSize: 28, fontWeight: '700', letterSpacing: -0.6, lineHeight: 40, marginTop: spacing.md },
});
